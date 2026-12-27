import { useCallback, useState } from "react";

interface SpeechRecInstance {
  lang: string;
  interimResults: boolean;
  onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
  onerror: () => void;
  onend: () => void;
  start: () => void;
}

export function useVoiceSpeech(onTranscript: (text: string) => void, onError: (msg: string) => void) {
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [listening, setListening] = useState(false);

  const speakText = useCallback(
    (text: string) => {
      if (!voiceEnabled || typeof window === "undefined" || !("speechSynthesis" in window)) return;
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.rate = 1.02;
      window.speechSynthesis.speak(utter);
    },
    [voiceEnabled]
  );

  const startListening = useCallback(() => {
    const SpeechRec =
      (window as unknown as { webkitSpeechRecognition?: new () => SpeechRecInstance; SpeechRecognition?: new () => SpeechRecInstance })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => SpeechRecInstance }).webkitSpeechRecognition;

    if (!SpeechRec) {
      onError("Web Speech recognition is unavailable in this browser; please type or use quick presets.");
      return;
    }

    const rec = new SpeechRec();
    rec.lang = "en-IN";
    rec.interimResults = false;
    setListening(true);
    rec.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript || "";
      if (transcript) onTranscript(transcript);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    rec.start();
  }, [onError, onTranscript]);

  return {
    voiceEnabled,
    setVoiceEnabled,
    listening,
    speakText,
    startListening,
  };
}
