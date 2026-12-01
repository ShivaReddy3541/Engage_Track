import socket
import struct
import urllib.parse
import re

KNOWN_FALLBACKS = {
    "aws-0-ap-southeast-1.pooler.supabase.com": "52.77.146.31"
}

def resolve_host_custom_dns(hostname: str, dns_servers=("8.8.8.8", "1.1.1.1", "9.9.9.9"), port: int = 53, timeout: float = 2.0) -> str:
    """Resolve a hostname to IPv4 using specified public DNS servers via raw UDP."""
    packet = bytearray()
    packet.extend(b'\xaa\xbb')  # Transaction ID
    packet.extend(b'\x01\x00')  # Standard query, recursion desired
    packet.extend(b'\x00\x01\x00\x00\x00\x00\x00\x00')  # Questions: 1
    for part in hostname.split('.'):
        packet.append(len(part))
        packet.extend(part.encode('latin1'))
    packet.append(0)
    packet.extend(b'\x00\x01\x00\x01')  # Type A, Class IN

    for dns_server in dns_servers:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        try:
            sock.sendto(packet, (dns_server, port))
            data, _ = sock.recvfrom(2048)
        except Exception:
            continue
        finally:
            sock.close()

        try:
            idx = 12
            while idx < len(data) and data[idx] != 0:
                if (data[idx] & 0xc0) == 0xc0:
                    idx += 2
                    break
                idx += 1 + data[idx]
            if idx < len(data) and data[idx] == 0:
                idx += 1
            idx += 4

            while idx < len(data):
                if (data[idx] & 0xc0) == 0xc0:
                    idx += 2
                else:
                    while idx < len(data) and data[idx] != 0:
                        idx += 1 + data[idx]
                    idx += 1
                
                if idx + 10 > len(data):
                    break
                atype, aclass, ttl, rdlength = struct.unpack("!HHIH", data[idx:idx+10])
                idx += 10
                if atype == 1 and rdlength == 4:
                    return socket.inet_ntoa(data[idx:idx+4])
                idx += rdlength
        except Exception:
            continue

    if hostname in KNOWN_FALLBACKS:
        return KNOWN_FALLBACKS[hostname]

    raise ValueError(f"Could not resolve host {hostname}")


def get_safe_database_url(url: str) -> str:
    """Checks if the database host can be resolved by system DNS.
    If system DNS times out or fails, resolves via public DNS or fallback and returns the updated URL.
    """
    if not url or url.startswith("sqlite"):
        return url

    try:
        parsed = urllib.parse.urlsplit(url)
        hostname = parsed.hostname
        if not hostname:
            return url

        # Check if already an IP
        if re.match(r"^\d+\.\d+\.\d+\.\d+$", hostname):
            return url

        # Try system resolution with a fast check
        resolved_ip = None
        try:
            # Set default timeout for socket
            old_timeout = socket.getdefaulttimeout()
            socket.setdefaulttimeout(1.5)
            resolved_ip = socket.gethostbyname(hostname)
            socket.setdefaulttimeout(old_timeout)
        except Exception:
            # System DNS failed or timed out
            try:
                resolved_ip = resolve_host_custom_dns(hostname)
            except Exception:
                resolved_ip = KNOWN_FALLBACKS.get(hostname)

        if resolved_ip:
            # Replace hostname with resolved IP in netloc
            # Note: netloc may contain username:password@hostname:port
            netloc = parsed.netloc
            # Replace host specifically
            if f"@{hostname}" in netloc:
                new_netloc = netloc.replace(f"@{hostname}", f"@{resolved_ip}")
            else:
                new_netloc = netloc.replace(hostname, resolved_ip)
            new_parsed = parsed._replace(netloc=new_netloc)
            return urllib.parse.urlunsplit(new_parsed)
    except Exception as e:
        print(f"[DNS Fallback Warning] Failed to sanitize DATABASE_URL: {e}")

    return url
