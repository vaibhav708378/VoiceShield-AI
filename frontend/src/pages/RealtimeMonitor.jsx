import { useCallback, useEffect, useRef, useState } from "react";
import API from "../services/api";

const WS_BASE = import.meta.env.VITE_WS_URL
  || `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}`;

function RealtimeMonitor() {
  const [consent, setConsent] = useState(false);
  const [recording, setRecording] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const [status, setStatus] = useState("Ready");
  const [events, setEvents] = useState([]);
  const socketRef = useRef(null);
  const streamRef = useRef(null);
  const audioContextRef = useRef(null);
  const sourceRef = useRef(null);
  const processorRef = useRef(null);
  const muteRef = useRef(null);

  const releaseAudio = useCallback(() => {
    processorRef.current?.disconnect();
    sourceRef.current?.disconnect();
    muteRef.current?.disconnect();
    processorRef.current = null;
    sourceRef.current = null;
    muteRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (audioContextRef.current && audioContextRef.current.state !== "closed") {
      audioContextRef.current.close();
    }
    audioContextRef.current = null;
  }, []);

  useEffect(() => () => {
    releaseAudio();
    if (socketRef.current?.readyState === WebSocket.OPEN) socketRef.current.close();
  }, [releaseAudio]);

  const start = async () => {
    if (!consent || connecting || recording) return;
    setConnecting(true);
    setStatus("Connecting securely…");
    setEvents([]);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const audioContext = new AudioContext();
      audioContextRef.current = audioContext;
      await audioContext.resume();
      const ticketResponse = await API.post("/api/realtime/ticket");
      const socket = new WebSocket(`${WS_BASE}/ws/audio`, [
        "voiceshield",
        ticketResponse.data.ticket,
      ]);
      socketRef.current = socket;

      socket.onopen = () => {
        socket.send(JSON.stringify({
          type: "start",
          consent: true,
          format: "pcm_s16le",
          sample_rate: audioContext.sampleRate,
        }));
        const source = audioContext.createMediaStreamSource(stream);
        const processor = audioContext.createScriptProcessor(4096, 1, 1);
        const mute = audioContext.createGain();
        mute.gain.value = 0;
        processor.onaudioprocess = (event) => {
          if (socket.readyState !== WebSocket.OPEN) return;
          const input = event.inputBuffer.getChannelData(0);
          const pcm = new Int16Array(input.length);
          for (let index = 0; index < input.length; index += 1) {
            const sample = Math.max(-1, Math.min(1, input[index]));
            pcm[index] = sample < 0 ? sample * 32768 : sample * 32767;
          }
          socket.send(pcm.buffer);
        };
        source.connect(processor);
        processor.connect(mute);
        mute.connect(audioContext.destination);
        sourceRef.current = source;
        processorRef.current = processor;
        muteRef.current = mute;
        setConnecting(false);
        setRecording(true);
        setStatus("Listening — analysis updates every 3 seconds");
      };

      socket.onmessage = (message) => {
        const event = JSON.parse(message.data);
        setEvents((current) => [...current.slice(-7), event]);
        if (event.type === "started") setStatus("Connected — microphone audio is not stored");
        if (event.type === "error") setStatus(event.message);
        if (event.type === "complete") {
          setFinishing(false);
          setRecording(false);
          setStatus("Stream complete");
          releaseAudio();
        }
      };
      socket.onerror = () => setStatus("WebSocket connection failed");
      socket.onclose = () => {
        setConnecting(false);
        setFinishing(false);
        setRecording(false);
        releaseAudio();
      };
    } catch (error) {
      releaseAudio();
      setConnecting(false);
      setFinishing(false);
      setRecording(false);
      setStatus(error.response?.data?.detail || "Could not start microphone analysis.");
    }
  };

  const stop = () => {
    const socket = socketRef.current;
    releaseAudio();
    setRecording(false);
    if (socket?.readyState === WebSocket.OPEN) {
      setFinishing(true);
      setStatus("Finishing the current audio window…");
      socket.send(JSON.stringify({ type: "finish" }));
    } else {
      setFinishing(false);
      setConnecting(false);
      setRecording(false);
      setStatus("Monitoring stopped");
    }
  };

  return (
    <section className="panel realtime-panel">
      <div className="panel-header">
        <div>
          <p className="eyebrow">04 / LIVE MICROPHONE</p>
          <h2>Real-time audio windows</h2>
        </div>
        <span className="tag tag-muted">Not phone-call monitoring</span>
      </div>
      <p className="muted">
        Streams consented microphone audio as PCM to the backend and analyzes
        three-second windows. Audio is held temporarily in memory and discarded.
        Speaker and scam signals are not inferred in this stream mode.
      </p>
      <label className="check-row">
        <input
          type="checkbox"
          checked={consent}
          onChange={(event) => setConsent(event.target.checked)}
          disabled={recording}
        />
        I have permission to stream and analyze this microphone audio.
      </label>
      <div className="inline-actions">
        {!recording ? (
          <button
            className="primary-button"
            onClick={start}
            disabled={!consent || connecting}
          >
            {connecting ? "Connecting…" : "Start live analysis"}
          </button>
        ) : (
          <button
            className="secondary-button"
            onClick={stop}
            disabled={finishing}
          >
            {finishing ? "Finishing…" : "Stop and finish"}
          </button>
        )}
        <span className="muted small">{status}</span>
      </div>
      <div className="stream-results">
        {events.filter((event) => event.type === "analysis").map((event) => (
          <article className="history-row" key={event.window}>
            <span>Window {event.window}: {event.signals.deepfake.label}</span>
            <span className="tag tag-muted">
              risk {event.risk.risk_level}
            </span>
          </article>
        ))}
        {events.filter((event) => event.type === "error").map((event, index) => (
          <p className="error-message" key={`${event.code}-${index}`}>{event.message}</p>
        ))}
      </div>
    </section>
  );
}

export default RealtimeMonitor;
