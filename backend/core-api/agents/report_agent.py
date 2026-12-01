import json

class ReportAgent:
    """
    Agent responsible for generating post-class summary reports
    and tracking attendance metrics.
    """
    
    def __init__(self, absence_allowed_mins: int = 5):
        self.absence_allowed_mins = absence_allowed_mins
        
    def generate_post_class_report(self, student_id: str, total_time_connected: float, total_anomalies: int) -> dict:
        """
        Compiles the attendance and anomaly metrics into a final report.
        """
        connected_mins = total_time_connected / 60
        
        # Determine attendance status based on teacher's allowed absence
        if connected_mins < self.absence_allowed_mins:
            attendance_status = "ABSENT"
        else:
            attendance_status = "PRESENT"
            
        risk_level = "LOW"
        if total_anomalies > 5:
            risk_level = "HIGH"
        elif total_anomalies > 0:
            risk_level = "MEDIUM"
            
        report = {
            "student_id": student_id,
            "attendance": attendance_status,
            "time_connected_mins": round(connected_mins, 2),
            "total_anomalies_flagged": total_anomalies,
            "risk_level": risk_level,
            "summary": f"Student was {attendance_status}. They had {total_anomalies} flagged incidents."
        }
        
        return report
