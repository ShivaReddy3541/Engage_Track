import React, { useEffect, useRef, useState } from 'react';
import { getWsUrl } from '../config/api';

export default function AIProctorAgent({ 
  videoRef, 
  isHostOrAdmin, 
  onViolation, 
  isActive, 
  videoEnabled = true, 
  isRealCamera = true,
  onFaceStatusChange
}) {
  const [modelsLoaded, setModelsLoaded] = useState(false);
  const [audioListening, setAudioListening] = useState(false);
  const [currentFaceStatus, setCurrentFaceStatus] = useState({ ok: true });
  
  const faceCheckInterval = useRef(null);
  const frameCounter = useRef(0);
  const speechRecognition = useRef(null);
  const wsRef = useRef(null);

  // 1. Setup WebSocket to FastAPI backend (Gemini analysis)
  useEffect(() => {
    if (isHostOrAdmin || !isActive) return;
    
    const studentId = "std_" + Math.floor(Math.random() * 1000);
    const meetingId = "meet_demo";
    
    wsRef.current = new WebSocket(getWsUrl(`/api/ws/proctor/${studentId}/${meetingId}`));
    
    wsRef.current.onopen = () => console.log("AI Proctor: Connected to Gemini Backend WebSocket");
    
    wsRef.current.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.warning) {
          if (onViolation) onViolation('warning', `Gemini AI: ${data.warning}`);
        }
      } catch (err) {
        console.error("Failed to parse websocket message", err);
      }
    };
    
    return () => {
      if (wsRef.current) wsRef.current.close();
    };
  }, [isHostOrAdmin, isActive, onViolation]);

  // 2. Load face-api.js models (Tiny Face Detector + Tiny Face Landmarks 68) from CDN
  useEffect(() => {
    if (isHostOrAdmin || !isActive) return;

    const loadModels = async () => {
      try {
        if (!window.faceapi) {
          console.warn("faceapi not found on window object.");
          return;
        }
        const MODEL_URL = 'https://cdn.jsdelivr.net/npm/@vladmandic/face-api/model/';
        await window.faceapi.nets.tinyFaceDetector.loadFromUri(MODEL_URL);
        try {
          await window.faceapi.nets.faceLandmark68TinyNet.loadFromUri(MODEL_URL);
          console.log("AI Proctor: Face Landmarks 68 Tiny loaded.");
        } catch (landmarkErr) {
          console.warn("Face landmarks model load warning:", landmarkErr);
        }
        console.log("AI Proctor: Face models loaded successfully.");
        setModelsLoaded(true);
      } catch (err) {
        console.error("Failed to load face-api models:", err);
      }
    };
    
    loadModels();
  }, [isHostOrAdmin, isActive]);

  // 3. Real-Time Video Analysis Loop (Runs every 350ms for instant gaze & face verification)
  useEffect(() => {
    if (!modelsLoaded || isHostOrAdmin || !isActive || !videoRef?.current) return;

    const analyzeVideo = async () => {
      // AI only evaluates when camera is enabled and using real hardware
      if (!videoEnabled || !isRealCamera) {
        return;
      }

      const video = videoRef.current;
      if (!video || video.paused || video.ended || video.readyState < 2 || video.videoWidth === 0) {
        return;
      }

      try {
        let detections = [];
        const hasLandmarksNet = !!window.faceapi.nets.faceLandmark68TinyNet?.params;
        const detectorOptions = new window.faceapi.TinyFaceDetectorOptions({ inputSize: 224, scoreThreshold: 0.45 });

        if (hasLandmarksNet) {
          detections = await window.faceapi.detectAllFaces(video, detectorOptions).withFaceLandmarks(true);
        } else {
          detections = await window.faceapi.detectAllFaces(video, detectorOptions);
        }

        // --- Check 1: Face Presence (Hand covering camera, stepped away, etc.) ---
        if (!detections || detections.length === 0) {
          const status = {
            ok: false,
            reason: 'No face detected in camera frame. Please keep your face clearly visible.'
          };
          setCurrentFaceStatus(status);
          if (onFaceStatusChange) onFaceStatusChange(status);
          return;
        }

        // --- Check 2: Multiple Faces Check ---
        if (detections.length > 1) {
          const status = {
            ok: false,
            reason: 'Multiple faces detected in frame. Only the student should be in view.'
          };
          setCurrentFaceStatus(status);
          if (onFaceStatusChange) onFaceStatusChange(status);
          return;
        }

        // --- Check 3: Head Orientation & Gaze Towards Screen ---
        const det = detections[0];
        if (det.landmarks) {
          const landmarks = det.landmarks;
          const leftEye = landmarks.getLeftEye();
          const rightEye = landmarks.getRightEye();
          const nose = landmarks.getNose();
          const mouth = landmarks.getMouth();

          if (leftEye && rightEye && nose && mouth && leftEye.length > 0 && rightEye.length > 0 && nose.length > 0 && mouth.length > 0) {
            const leftEyeCenter = {
              x: leftEye.reduce((s, p) => s + p.x, 0) / leftEye.length,
              y: leftEye.reduce((s, p) => s + p.y, 0) / leftEye.length
            };
            const rightEyeCenter = {
              x: rightEye.reduce((s, p) => s + p.x, 0) / rightEye.length,
              y: rightEye.reduce((s, p) => s + p.y, 0) / rightEye.length
            };
            const eyesCenterY = (leftEyeCenter.y + rightEyeCenter.y) / 2;
            const noseTip = nose[3] || nose[nose.length - 1];
            const mouthCenterY = mouth.reduce((s, p) => s + p.y, 0) / mouth.length;
            const eyeDist = Math.hypot(rightEyeCenter.x - leftEyeCenter.x, rightEyeCenter.y - leftEyeCenter.y);

            // 3a. Sideways head turn (looking left/right away from screen)
            const distLeft = Math.abs(noseTip.x - leftEyeCenter.x);
            const distRight = Math.abs(rightEyeCenter.x - noseTip.x);
            const ratio = distLeft / (distRight + 0.001);

            if (ratio < 0.35 || ratio > 2.85) {
              const status = {
                ok: false,
                reason: 'Looking away from screen. Please look directly at the screen.'
              };
              setCurrentFaceStatus(status);
              if (onFaceStatusChange) onFaceStatusChange(status);
              return;
            }

            // 3b. Head bowed down, chin resting on hand, face slumped/obscured
            const eyeToMouth = mouthCenterY - eyesCenterY;
            if (noseTip.y >= mouthCenterY || eyeToMouth < eyeDist * 0.35) {
              const status = {
                ok: false,
                reason: 'Head bowed down or face obscured. Please look up clearly at the screen.'
              };
              setCurrentFaceStatus(status);
              if (onFaceStatusChange) onFaceStatusChange(status);
              return;
            }
          }
        }

        // --- All Criteria Passed: Clear Face & Eyes Oriented to Screen ---
        const okStatus = { ok: true };
        setCurrentFaceStatus(okStatus);
        if (onFaceStatusChange) onFaceStatusChange(okStatus);

        // --- Remote Gemini Analysis (Throttled: 1 frame every ~4.2 seconds) ---
        frameCounter.current += 1;
        if (frameCounter.current % 12 === 0 && wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
          const canvas = document.createElement('canvas');
          canvas.width = 320; 
          canvas.height = 240;
          const ctx = canvas.getContext('2d');
          ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
          const base64Frame = canvas.toDataURL('image/jpeg', 0.5); 
          wsRef.current.send(base64Frame);
        }
        
      } catch (err) {
        console.warn("AI Proctor analysis tick error:", err);
      }
    };

    faceCheckInterval.current = setInterval(analyzeVideo, 350);

    return () => {
      if (faceCheckInterval.current) clearInterval(faceCheckInterval.current);
    };
  }, [modelsLoaded, isHostOrAdmin, isActive, videoRef, onFaceStatusChange, videoEnabled, isRealCamera]);

  // 4. Audio Monitoring (Speech Recognition for Profanity/Abuse)
  useEffect(() => {
    if (isHostOrAdmin || !isActive) return;

    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      console.warn("Speech Recognition API not supported in this browser.");
      return;
    }

    speechRecognition.current = new SpeechRec();
    speechRecognition.current.continuous = true;
    speechRecognition.current.interimResults = false;
    speechRecognition.current.lang = 'en-US';

    speechRecognition.current.onresult = (event) => {
      const transcript = Array.from(event.results)
        .map(result => result[0].transcript)
        .join('').toLowerCase();
        
      const bannedWords = ['abuse', 'cheat', 'stupid', 'idiot', 'spam', 'hack', 'fuck', 'shit'];
      
      const hasAbuse = bannedWords.some(w => transcript.includes(w));
      if (hasAbuse) {
        if (onViolation) onViolation('audio_abuse', 'Inappropriate or abusive language detected via microphone.');
      }
    };

    speechRecognition.current.onstart = () => setAudioListening(true);
    speechRecognition.current.onerror = (e) => {
      console.log("Speech recognition error/stopped:", e.error);
      setAudioListening(false);
    };
    speechRecognition.current.onend = () => {
      if (isActive && !isHostOrAdmin) {
        try { speechRecognition.current.start(); } catch(e){}
      }
    };

    try {
      speechRecognition.current.start();
    } catch (e) {
      console.warn("Could not start speech recognition automatically:", e);
    }

    return () => {
      if (speechRecognition.current) {
        speechRecognition.current.stop();
      }
    };
  }, [isHostOrAdmin, isActive, onViolation]);

  if (isHostOrAdmin || !isActive) return null;

  return (
    <div className="absolute top-4 left-4 z-20 flex items-center gap-2">
      <div className={`px-2.5 py-1 text-[10px] font-bold rounded-lg flex items-center gap-1.5 backdrop-blur-md border shadow-sm transition-all ${
        !videoEnabled 
          ? 'bg-red-500/20 text-red-400 border-red-500/30'
          : !isRealCamera
            ? 'bg-amber-500/20 text-amber-400 border-amber-500/30'
            : !currentFaceStatus.ok
              ? 'bg-rose-500/25 text-rose-300 border-rose-500/40 animate-pulse'
              : modelsLoaded 
                ? 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30' 
                : 'bg-amber-500/20 text-amber-400 border-amber-500/30'
      }`}>
        <span className={`h-2 w-2 rounded-full ${
          !videoEnabled 
            ? 'bg-red-400' 
            : !isRealCamera
              ? 'bg-amber-400 animate-pulse'
              : !currentFaceStatus.ok
                ? 'bg-rose-400 animate-ping'
                : modelsLoaded 
                  ? 'bg-emerald-400 animate-pulse' 
                  : 'bg-amber-400 animate-pulse'
        }`}></span>
        {!videoEnabled 
          ? 'Camera Off (AI Paused)' 
          : !isRealCamera 
            ? 'Connecting Camera...' 
            : !currentFaceStatus.ok
              ? 'Face Alert Active'
              : modelsLoaded 
                ? 'Face & Gaze Verified' 
                : 'Loading Face AI...'}
      </div>
      {audioListening && (
        <div className="px-2 py-1 text-[10px] font-bold rounded-lg flex items-center gap-1 backdrop-blur-md bg-indigo-500/20 text-indigo-400 border border-indigo-500/30">
          <span className="h-2 w-2 rounded-full bg-indigo-400 animate-pulse"></span>
          Audio AI Monitor
        </div>
      )}
    </div>
  );
}
