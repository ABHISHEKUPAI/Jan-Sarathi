import React, { useState, useEffect, useRef } from "react";
import {
  Send,
  ShieldCheck,
  FileCheck,
  ExternalLink,
  Loader2,
  Camera,
  Mic,
  Square,
  X,
  MapPin,
  CheckCircle2,
  AlertCircle,
  Menu,
  Sparkles,
  Volume2,
  VolumeX,
} from "lucide-react";
import { api } from "../api";
import type {
  Case,
  Message,
  SourceCitation,
  ComplaintDraftSummary,
  ImageQualityAssessment,
} from "../types/api";
import { ComplaintDraftCard } from "./ComplaintDraftCard";

interface CaseWorkspaceProps {
  currentCase: Case | null;
  language: "en" | "hi";
  onOpenTracking: (complaintId: string) => void;
  onToggleSidebar?: () => void;
  onCaseCreated?: (newCase: Case) => void;
  onDeleteCase?: (caseId: string) => Promise<void>;
}

interface EnrichedMessage extends Message {
  citations?: SourceCitation[];
  evidenceAssessment?: ImageQualityAssessment;
  role?: "user" | "assistant";
}

export const CaseWorkspace: React.FC<CaseWorkspaceProps> = ({
  currentCase,
  language,
  onOpenTracking,
  onToggleSidebar,
  onCaseCreated,
  onDeleteCase,
}) => {
  const [messages, setMessages] = useState<EnrichedMessage[]>([]);
  const [inputText, setInputText] = useState("");
  const [loading, setLoading] = useState(false);
  const [activeDraft, setActiveDraft] = useState<ComplaintDraftSummary | null>(null);
  const [awaitingProof, setAwaitingProof] = useState(false);
  const [evidenceRejected, setEvidenceRejected] = useState(false);

  // Multimodal states: Camera & Voice (Input + TTS Voice Output)
  const [uploadingPhoto, setUploadingPhoto] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [micLevel, setMicLevel] = useState(0);
  const [voiceProcessing, setVoiceProcessing] = useState(false);
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [speakingMsgId, setSpeakingMsgId] = useState<string | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const timerIntervalRef = useRef<number | null>(null);
  const levelRafRef = useRef<number | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const isCancelledRef = useRef<boolean>(false);
  const streamRef = useRef<MediaStream | null>(null);
  const loadedCaseIdRef = useRef<string | null>(null);
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);
  const audioUrlRef = useRef<string | null>(null);
  const speakRequestSeqRef = useRef<number>(0);

  // Load message history and active draft on case change
  useEffect(() => {
    if (!currentCase) {
      loadedCaseIdRef.current = null;
      setMessages([]);
      setActiveDraft(null);
      return;
    }

    if (loadedCaseIdRef.current === currentCase.id) {
      return;
    }
    loadedCaseIdRef.current = currentCase.id;

    const loadCaseDetails = async () => {
      try {
        const rawMsgs = await api.cases.getMessages(currentCase.id);
        let expectUser = true;
        setMessages(
          rawMsgs.map((m) => {
            if (m.content.startsWith("⚡ [Automated SLA Watchdog Update]")) {
              return { ...m, role: "assistant" as const };
            }
            const role: "user" | "assistant" = expectUser ? "user" : "assistant";
            expectUser = !expectUser;
            return { ...m, role };
          })
        );

        // Fetch existing complaint draft or submitted grievance if present
        await syncDraftFromCaseComplaints(currentCase.id);
      } catch (err) {
        console.error("Failed to load case details", err);
      }
    };

    loadCaseDetails();
  }, [currentCase?.id]);

  const syncDraftFromCaseComplaints = async (caseId: string) => {
    const complaints = await api.complaints.list(caseId);
    const activeOrSubmitted = complaints.find(
      (c) =>
        c.description_draft ||
        [
          "submitted",
          "acknowledged",
          "in_progress",
          "resolved",
          "closed",
        ].includes(c.status)
    );
    if (activeOrSubmitted) {
      const payloadObj = activeOrSubmitted.structured_payload || {};
      const restoredFields = Object.entries(payloadObj)
        .filter(([, val]) => val !== null && val !== undefined && String(val).trim() !== "")
        .map(([k, val]) => ({
          key: k,
          label: k.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
          value: String(val),
        }));
      setActiveDraft({
        id: activeOrSubmitted.id,
        case_id: activeOrSubmitted.case_id,
        category: activeOrSubmitted.category,
        status: activeOrSubmitted.status,
        location_address: activeOrSubmitted.location_address,
        location_ward: activeOrSubmitted.location_ward,
        authority_name: activeOrSubmitted.assigned_officer_tier?.includes("PHED")
          ? "Public Health Engineering Dept (PHED / Jaipur Jal Board)"
          : activeOrSubmitted.assigned_officer_tier?.includes("JMC")
          ? "Jaipur Municipal Corporation"
          : "Municipal Grievance Redressal Wing",
        channel_name: "Jaipur Samadhan Citizen Portal",
        expected_resolution_days: activeOrSubmitted.expected_resolution_days,
        is_complete: true,
        missing_fields: [],
        structured_fields: restoredFields,
        draft_description: activeOrSubmitted.description_draft || activeOrSubmitted.description_original,
        payload_checksum_sha256: activeOrSubmitted.payload_checksum_sha256,
        assigned_officer_tier: activeOrSubmitted.assigned_officer_tier,
      });
    } else {
      setActiveDraft(null);
    }
  };

  // Scroll to bottom on new message or active draft change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, activeDraft, uploadingPhoto, voiceProcessing]);

  // Cleanup audio stream & TTS synthesis on unmount
  useEffect(() => {
    return () => {
      if (timerIntervalRef.current) clearInterval(timerIntervalRef.current);
      if (levelRafRef.current) cancelAnimationFrame(levelRafRef.current);
      if (audioContextRef.current) {
        audioContextRef.current.close().catch(() => undefined);
      }
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
      }
      if (audioPlayerRef.current) {
        audioPlayerRef.current.pause();
        audioPlayerRef.current = null;
      }
      if (audioUrlRef.current) {
        URL.revokeObjectURL(audioUrlRef.current);
        audioUrlRef.current = null;
      }
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  const stopSpeech = () => {
    speakRequestSeqRef.current += 1;
    if (audioPlayerRef.current) {
      audioPlayerRef.current.onended = null;
      audioPlayerRef.current.onerror = null;
      audioPlayerRef.current.pause();
      audioPlayerRef.current.removeAttribute("src");
      audioPlayerRef.current.load();
    }
    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setSpeakingMsgId(null);
  };

  const speakWithBrowserFallback = (
    cleaned: string,
    targetLang: string
  ) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      setSpeakingMsgId(null);
      return;
    }
    const voices = window.speechSynthesis.getVoices();
    if (!voices || voices.length === 0) {
      setSpeakingMsgId(null);
      return;
    }

    window.speechSynthesis.cancel();
    window.setTimeout(() => {
      const utterance = new SpeechSynthesisUtterance(cleaned);
      utterance.lang = targetLang;
      utterance.rate = 0.98;
      const matchedVoice =
        voices.find((v) => v.lang.toLowerCase() === targetLang.toLowerCase()) ||
        voices.find((v) =>
          v.lang.toLowerCase().startsWith(targetLang.slice(0, 2).toLowerCase())
        );
      if (matchedVoice) {
        utterance.voice = matchedVoice;
      }
      utterance.onend = () => setSpeakingMsgId(null);
      utterance.onerror = () => setSpeakingMsgId(null);
      window.speechSynthesis.speak(utterance);
    }, 60);
  };

  const speakReply = async (text: string, msgId: string, langHint?: string) => {
    stopSpeech();

    const cleaned = text
      .replace(/https?:\/\/\S+/g, "")
      .replace(/[•*#`_]/g, " ")
      .replace(/\s+/g, " ")
      .trim();
    if (!cleaned) return;

    const hasDevanagari = /[\u0900-\u097F]/.test(cleaned);
    const targetLang =
      langHint || (hasDevanagari || language === "hi" ? "hi-IN" : "en-IN");

    const reqId = ++speakRequestSeqRef.current;
    setSpeakingMsgId(msgId);

    try {
      const streamUrl = api.voice.getStreamUrl(cleaned, targetLang, true);
      if (!audioPlayerRef.current) {
        audioPlayerRef.current = new Audio();
      }
      const audio = audioPlayerRef.current;
      audio.src = streamUrl;
      audio.onended = () => {
        if (reqId === speakRequestSeqRef.current) {
          setSpeakingMsgId(null);
        }
      };
      audio.onerror = () => {
        if (reqId !== speakRequestSeqRef.current) return;
        console.warn("Streaming TTS playback error; falling back to browser speechSynthesis.");
        speakWithBrowserFallback(cleaned, targetLang);
      };
      await audio.play();
    } catch (err) {
      if (reqId !== speakRequestSeqRef.current) return;
      console.warn("Neural TTS fallback to browser speechSynthesis:", err);
      speakWithBrowserFallback(cleaned, targetLang);
    }
  };

  // Helper to ensure an active case exists, auto-creating if needed
  const ensureCase = async (initialTitle?: string): Promise<Case> => {
    if (currentCase) return currentCase;

    const title = initialTitle ? initialTitle.slice(0, 80) : "New Citizen Inquiry";
    const newCase = await api.cases.create(title, "Municipal Grievance");
    loadedCaseIdRef.current = newCase.id;
    if (onCaseCreated) {
      onCaseCreated(newCase);
    }
    return newCase;
  };

  const handleSendMessage = async (textToSend?: string) => {
    const userText = (textToSend || inputText).trim();
    if (!userText || loading) return;

    if (!audioPlayerRef.current) {
      audioPlayerRef.current = new Audio();
    }
    setInputText("");
    setLoading(true);

    let activeCase = currentCase;
    if (!activeCase) {
      try {
        activeCase = await ensureCase(userText);
      } catch (err) {
        console.error("Failed to initialize case", err);
        setLoading(false);
        return;
      }
    }

    const tempUserMsg: EnrichedMessage = {
      id: "temp-" + Date.now(),
      case_id: activeCase.id,
      content: userText,
      created_at: new Date().toISOString(),
      role: "user",
    };
    setMessages((prev) => [...prev, tempUserMsg]);

    try {
      const response = await api.cases.chat(activeCase.id, userText, language);

      const assistantMsg: EnrichedMessage = {
        id: "resp-" + Date.now(),
        case_id: activeCase.id,
        content: response.reply,
        created_at: new Date().toISOString(),
        citations: response.citations,
        role: "assistant",
      };

      setMessages((prev) => [...prev, assistantMsg]);
      setAwaitingProof(response.next_step === "wait_for_proof");
      setEvidenceRejected(false);
      if (autoSpeak) {
        speakReply(response.reply, assistantMsg.id);
      }

      // Only update activeDraft when formal draft is formulated and complete
      if (response.complaint_draft && response.complaint_draft.is_complete) {
        setActiveDraft(response.complaint_draft);
      } else {
        setActiveDraft(null);
      }
    } catch (err) {
      console.error("Chat error", err);
      const errorMsg: EnrichedMessage = {
        id: "err-" + Date.now(),
        case_id: activeCase.id,
        content:
          language === "hi"
            ? "सहायता सेवा से संपर्क करने में त्रुटि हुई। कृपया पुनः प्रयास करें।"
            : "Error communicating with assistance service. Please retry.",
        created_at: new Date().toISOString(),
        role: "assistant",
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setLoading(false);
    }
  };

  // ----------------------------------------------------
  // Voice Recording via Whisper
  // ----------------------------------------------------
  const cleanupAudioMeter = () => {
    if (levelRafRef.current) {
      cancelAnimationFrame(levelRafRef.current);
      levelRafRef.current = null;
    }
    if (audioContextRef.current) {
      audioContextRef.current.close().catch(() => undefined);
      audioContextRef.current = null;
    }
    setMicLevel(0);
  };

  const startRecording = async () => {
    if (!navigator.mediaDevices?.getUserMedia) {
      alert("Microphone access is not supported by your browser or requires an HTTPS connection.");
      return;
    }

    stopSpeech();
    isCancelledRef.current = false;

    try {
      let stream: MediaStream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
            channelCount: 1,
          },
        });
      } catch {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      }
      streamRef.current = stream;

      // Setup live mic input meter via Web Audio API
      try {
        const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        if (AudioCtx) {
          const ctx = new AudioCtx();
          audioContextRef.current = ctx;
          const source = ctx.createMediaStreamSource(stream);
          const analyser = ctx.createAnalyser();
          analyser.fftSize = 256;
          source.connect(analyser);
          const dataArray = new Uint8Array(analyser.frequencyBinCount);
          const tick = () => {
            analyser.getByteTimeDomainData(dataArray);
            let peak = 0;
            for (let i = 0; i < dataArray.length; i++) {
              const v = Math.abs(dataArray[i] - 128) / 128;
              if (v > peak) peak = v;
            }
            setMicLevel(Math.min(100, Math.round(peak * 180)));
            levelRafRef.current = requestAnimationFrame(tick);
          };
          tick();
        }
      } catch {
        // Non-fatal if AudioContext unavailable
      }

      const candidateTypes = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/ogg;codecs=opus",
        "audio/mp4",
      ];
      const chosenMime = candidateTypes.find((t) => MediaRecorder.isTypeSupported(t));
      const recorder = chosenMime
        ? new MediaRecorder(stream, { mimeType: chosenMime })
        : new MediaRecorder(stream);
      const effectiveMime = recorder.mimeType || chosenMime || "audio/webm";
      mediaRecorderRef.current = recorder;
      audioChunksRef.current = [];

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      recorder.onstop = async () => {
        cleanupAudioMeter();
        if (streamRef.current) {
          streamRef.current.getTracks().forEach((track) => track.stop());
        }
        if (timerIntervalRef.current) {
          clearInterval(timerIntervalRef.current);
        }

        if (isCancelledRef.current) {
          audioChunksRef.current = [];
          setIsRecording(false);
          setRecordingSeconds(0);
          return;
        }

        const audioBlob = new Blob(audioChunksRef.current, { type: effectiveMime });
        if (audioBlob.size < 400) {
          setIsRecording(false);
          setRecordingSeconds(0);
          return;
        }

        await processVoiceAudio(audioBlob);
      };

      recorder.start(250);
      setIsRecording(true);
      setRecordingSeconds(0);

      timerIntervalRef.current = window.setInterval(() => {
        setRecordingSeconds((prev) => prev + 1);
      }, 1000);
    } catch (err) {
      cleanupAudioMeter();
      console.error("Failed to access microphone", err);
      alert("Could not access microphone. Please check browser permissions.");
      setIsRecording(false);
    }
  };

  const stopRecording = () => {
    isCancelledRef.current = false;
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === "recording") {
      mediaRecorderRef.current.stop();
    }
    setIsRecording(false);
  };

  const cancelRecording = () => {
    isCancelledRef.current = true;
    cleanupAudioMeter();
    if (timerIntervalRef.current) clearInterval(timerIntervalRef.current);
    if (mediaRecorderRef.current && mediaRecorderRef.current.state === "recording") {
      mediaRecorderRef.current.stop();
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
    }
    audioChunksRef.current = [];
    setIsRecording(false);
    setRecordingSeconds(0);
  };

  const processVoiceAudio = async (audioBlob: Blob) => {
    setVoiceProcessing(true);
    let activeCase = currentCase;
    if (!activeCase) {
      try {
        activeCase = await ensureCase("Voice Grievance");
      } catch (err) {
        console.error("Failed to initialize case for voice", err);
        setVoiceProcessing(false);
        return;
      }
    }

    try {
      const langHint = language === "hi" ? "hi" : undefined;
      const turnResponse = await api.voice.voiceTurn(activeCase.id, audioBlob, langHint);

      const userMsg: EnrichedMessage = {
        id: "voice-u-" + Date.now(),
        case_id: activeCase.id,
        content: turnResponse.audio_transcript || "(No audible speech detected)",
        created_at: new Date().toISOString(),
        role: "user",
      };

      const assistantMsg: EnrichedMessage = {
        id: "voice-a-" + Date.now(),
        case_id: activeCase.id,
        content: turnResponse.reply_message,
        created_at: new Date().toISOString(),
        role: "assistant",
      };

      setMessages((prev) => [...prev, userMsg, assistantMsg]);
      setAwaitingProof(turnResponse.next_step === "wait_for_proof");
      setEvidenceRejected(false);
      if (autoSpeak) {
        speakReply(
          turnResponse.reply_message,
          assistantMsg.id,
          turnResponse.speech_lang_tag
        );
      }

      if (turnResponse.requires_approval && turnResponse.draft_description) {
        setActiveDraft({
          id: activeCase.id,
          case_id: activeCase.id,
          category: turnResponse.category || undefined,
          status: "awaiting_approval",
          is_complete: true,
          missing_fields: [],
          structured_fields: turnResponse.structured_fields || [],
          draft_description: turnResponse.draft_description,
          payload_checksum_sha256: turnResponse.approval_hash || undefined,
          expected_resolution_days: turnResponse.expected_days || undefined,
          assigned_officer_tier: turnResponse.assigned_officer_tier || undefined,
        });
      }
    } catch (err) {
      console.error("Voice turn processing error", err);
      const errMsg: EnrichedMessage = {
        id: "err-voice-" + Date.now(),
        case_id: activeCase.id,
        content:
          language === "hi"
            ? "आवाज़ को प्रोसेस नहीं किया जा सका। कृपया स्पष्ट आवाज़ में पुनः प्रयास करें।"
            : "Could not transcribe audio. Please verify microphone clarity and retry.",
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, errMsg]);
    } finally {
      setVoiceProcessing(false);
      setRecordingSeconds(0);
    }
  };

  // ----------------------------------------------------
  // Camera & Photo Evidence Upload via OpenCV
  // ----------------------------------------------------
  const handlePhotoSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploadingPhoto(true);

    let activeCase = currentCase;
    if (!activeCase) {
      try {
        activeCase = await ensureCase("Photo Evidence Grievance");
      } catch (err) {
        console.error("Failed to initialize case for photo", err);
        setUploadingPhoto(false);
        return;
      }
    }

    const hasRecentHindi = messages
      .slice(-4)
      .some((m) => /[\u0900-\u097F]/.test(m.content || ""));
    const effectiveEvidenceLang: "en" | "hi" =
      language === "hi" || hasRecentHindi ? "hi" : "en";

    const tempUserMsg: EnrichedMessage = {
      id: "photo-u-" + Date.now(),
      case_id: activeCase.id,
      content:
        effectiveEvidenceLang === "hi"
          ? `[फ़ोटो साक्ष्य संलग्न किया]: ${file.name}`
          : `[Attached Evidence Photo]: ${file.name}`,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMsg]);

    try {
      const wasAwaitingProof = awaitingProof;
      const assessment = await api.vision.uploadEvidence(
        activeCase.id,
        file,
        effectiveEvidenceLang
      );
      const updatedMsgs = await api.cases.getMessages(activeCase.id);
      const lastMsg = updatedMsgs[updatedMsgs.length - 1];

      if (lastMsg) {
        const enrichedLast: EnrichedMessage = {
          ...lastMsg,
          evidenceAssessment: assessment,
          role: "assistant",
        };
        setMessages([...updatedMsgs.slice(0, -1), enrichedLast]);
        if (autoSpeak) {
          speakReply(lastMsg.content, lastMsg.id);
        }
      } else {
        setMessages(updatedMsgs);
      }

      if (!assessment.is_valid) {
        setAwaitingProof(true);
        setEvidenceRejected(true);
      } else {
        setEvidenceRejected(false);
        if (wasAwaitingProof) {
          setAwaitingProof(false);
        }
      }
      await syncDraftFromCaseComplaints(activeCase.id);
    } catch (err) {
      console.error("Photo upload error", err);
      const errMsg: EnrichedMessage = {
        id: "err-photo-" + Date.now(),
        case_id: activeCase.id,
        content: "Failed to analyze photo evidence. Please ensure it is a valid JPG/PNG.",
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, errMsg]);
    } finally {
      setUploadingPhoto(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    }
  };

  // Cryptographic citizen approval using SHA-256 consent checksum
  const handleApproveAndSubmit = async (caseId: string, payloadChecksum: string) => {
    const approvalReceipt = await api.cases.approve(caseId, payloadChecksum, "Approved by citizen in portal");

    setAwaitingProof(false);
    setEvidenceRejected(false);

    if (activeDraft) {
      setActiveDraft({
        ...activeDraft,
        status: "submitted",
        id: approvalReceipt.complaint_id || activeDraft.id,
      });
    }

    const hasRecentHindi = messages
      .slice(-4)
      .some((m) => /[\u0900-\u097F]/.test(m.content || ""));
    const effectiveLang = language === "hi" || hasRecentHindi ? "hi" : "en";

    const regId = approvalReceipt.external_grievance_id || "RJ26...";
    const sysMsg: EnrichedMessage = {
      id: "sys-" + Date.now(),
      case_id: caseId,
      content:
        effectiveLang === "hi"
          ? `आपकी शिकायत आधिकारिक रूप से दर्ज कर ली गई है और यह केस अब पूर्ण हो गया है।\n• आधिकारिक पंजीकरण संख्या: '${regId}'\n• स्थिति: Gateway Dispatched\n\nआप ऊपर 'स्थिति देखें' (Track Status) बटन से रीयल-टाइम प्रगति देख सकते हैं या नई समस्या के लिए नया केस बना सकते हैं।`
          : `Your grievance has been officially registered and this case is now concluded.\n• Registration ID: '${regId}'\n• Status: Gateway Dispatched\n\nYou can monitor live progress using Track Status above, or start a new case for another issue.`,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, sysMsg]);
    if (autoSpeak) {
      speakReply(sysMsg.content, sysMsg.id, effectiveLang === "hi" ? "hi-IN" : "en-IN");
    }
  };

  const handleConfirmResolved = async (complaintId: string) => {
    await api.complaints.confirmResolved(complaintId);
    if (activeDraft) {
      setActiveDraft({
        ...activeDraft,
        status: "resolved",
      });
    }
    const resolvedMsg: EnrichedMessage = {
      id: "sys-resolved-" + Date.now(),
      case_id: currentCase?.id || activeDraft?.case_id || "",
      content:
        language === "hi"
          ? "धन्यवाद! आपकी पुष्टि के बाद यह शिकायत 'Resolved' (समाधान पूर्ण) के रूप में दर्ज कर ली गई है। अब आप चाहें तो नीचे से यह चैट हटा सकते हैं।"
          : "Thank you for confirming. This grievance is now marked as Resolved. You can now delete this chat from your account if you wish.",
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, resolvedMsg]);
  };

  const formatSeconds = (sec: number) => {
    const mins = Math.floor(sec / 60);
    const s = sec % 60;
    return `${mins}:${s < 10 ? "0" : ""}${s}`;
  };

  return (
    <div className="flex-1 flex flex-col h-[calc(100vh-4rem)] bg-[#0b0e14] overflow-hidden">
      {/* Top Bar / Header */}
      <div className="px-4 sm:px-6 py-2.5 border-b border-zinc-800/90 bg-[#11151e] flex items-center justify-between shrink-0">
        <div className="flex items-center space-x-3">
          {onToggleSidebar && (
            <button
              onClick={onToggleSidebar}
              className="p-1.5 -ml-1 text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800/70 rounded-md transition-colors"
              title="Open Cases Drawer"
            >
              <Menu className="w-4 h-4" />
            </button>
          )}

          <div>
            <div className="flex items-center space-x-2">
              <h2 className="text-sm font-semibold text-zinc-100 line-clamp-1">
                {currentCase ? currentCase.title : language === "hi" ? "जन सारथी नागरिक संवाद" : "Jan Sarathi AI Assistant"}
              </h2>
              {currentCase && (
                <span className="text-[10px] font-mono text-zinc-400 bg-[#181e29] border border-zinc-800 px-1.5 py-0.5 rounded">
                  #{currentCase.id.slice(0, 8)}
                </span>
              )}
            </div>
            <p className="text-[11px] text-zinc-400 mt-0.5">
              Jaipur Municipal Corporation • Rajasthan Guaranteed Delivery of Public Services Act 2011
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-2">
          <button
            type="button"
            onClick={() => {
              if (!audioPlayerRef.current) {
                audioPlayerRef.current = new Audio();
              }
              if (autoSpeak) {
                stopSpeech();
                setAutoSpeak(false);
              } else {
                setAutoSpeak(true);
                const lastAsst = [...messages]
                  .reverse()
                  .find((m) => m.role === "assistant" || m.id.startsWith("resp-") || m.id.startsWith("voice-a-"));
                if (lastAsst) {
                  void speakReply(lastAsst.content, lastAsst.id);
                } else {
                  void speakReply(
                    language === "hi"
                      ? "जन सारथी वॉयस सहायक तैयार है।"
                      : "Jan Sarathi voice assistant is active.",
                    "welcome-tts"
                  );
                }
              }
            }}
            className={`inline-flex items-center space-x-1.5 text-xs font-medium px-2.5 py-1.5 rounded-md border transition-colors cursor-pointer ${
              autoSpeak
                ? "bg-emerald-950/60 border-emerald-800/60 text-emerald-200"
                : "bg-[#181e29] border-zinc-800 text-zinc-400 hover:text-zinc-200"
            }`}
            title={
              language === "hi"
                ? "सहायक उत्तर बोलकर सुनाएँ (TTS)"
                : "Toggle spoken voice replies (TTS)"
            }
          >
            {autoSpeak ? (
              <Volume2 className="w-3.5 h-3.5 text-emerald-400/85" />
            ) : (
              <VolumeX className="w-3.5 h-3.5 text-zinc-400" />
            )}
            <span className="hidden sm:inline">
              {language === "hi"
                ? autoSpeak
                  ? "आवाज़ उत्तर चालू"
                  : "आवाज़ बंद"
                : autoSpeak
                ? "Voice Reply On"
                : "Voice Muted"}
            </span>
          </button>

          {activeDraft?.status === "submitted" && (
            <button
              onClick={() => onOpenTracking(activeDraft.id)}
              className="flex items-center space-x-1.5 bg-[#1d2432] hover:bg-[#263042] text-zinc-100 border border-zinc-700 text-xs font-medium px-3 py-1.5 rounded-md transition-colors cursor-pointer"
            >
              <ExternalLink className="w-3 h-3" />
              <span>{language === "hi" ? "स्थिति देखें" : "Track Status"}</span>
            </button>
          )}
        </div>
      </div>

      {/* Main Conversation Stream */}
      <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-4 bg-[#0b0e14]">
        {messages.length === 0 ? (
          /* Clean Welcome Hero */
          <div className="max-w-2xl mx-auto py-12 sm:py-16 px-4 text-center">
            <div className="w-12 h-12 rounded-xl bg-[#161b25] border border-zinc-800 text-zinc-100 flex items-center justify-center mx-auto mb-4">
              <Sparkles className="w-6 h-6 text-emerald-400/80" />
            </div>

            <h3 className="text-lg font-semibold text-zinc-100 tracking-tight">
              {language === "hi" ? "जन सारथी (Jan Sarathi)" : "Jan Sarathi (जन सारथी)"}
            </h3>

            <p className="text-xs text-zinc-400 mt-2 max-w-lg mx-auto leading-relaxed">
              {language === "hi"
                ? "जयपुर नगर निगम एवं राज्य जन सेवाओं के लिए आपका संवादात्मक सहायक। अपनी समस्या नीचे लिखें या माइक से बोलें। हमारा एजेंटिक सिस्टम स्वतः संबंधित विभाग और समय-सीमा निर्धारित करेगा।"
                : "Your conversational assistant for Jaipur Municipal Corporation and public services. Simply describe your problem below or tap the mic to speak in Hindi or English. No forms or category dropdowns required."}
            </p>
          </div>
        ) : (
          messages.map((m, idx) => {
            const isUser =
              m.role === "user" ||
              (!m.role &&
                !m.id.startsWith("resp-") &&
                !m.id.startsWith("voice-a-") &&
                !m.id.startsWith("err-") &&
                (m.id.startsWith("temp-") ||
                  m.id.startsWith("voice-u-") ||
                  m.id.startsWith("photo-u-") ||
                  idx % 2 === 0));

            return (
              <div key={m.id} className="space-y-2">
                {/* Message Bubble */}
                <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
                  <div
                    className={`max-w-xl rounded-xl px-4 py-3 text-xs leading-relaxed ${
                      isUser
                        ? "bg-[#1e2636] border border-zinc-700/80 text-zinc-100 font-normal"
                        : "bg-[#12161f] border border-zinc-800/90 text-zinc-200"
                    }`}
                  >
                    {!isUser && (
                      <div className="flex items-center justify-between mb-1.5 text-zinc-400 font-medium text-[11px] border-b border-zinc-800/80 pb-1">
                        <div className="flex items-center space-x-1.5">
                          <ShieldCheck className="w-3.5 h-3.5 text-emerald-400/80" />
                          <span>Jan Sarathi Assistant</span>
                        </div>
                        <button
                          type="button"
                          onClick={() =>
                            speakingMsgId === m.id
                              ? stopSpeech()
                              : speakReply(m.content, m.id)
                          }
                          className="inline-flex items-center space-x-1 text-[10px] font-semibold text-zinc-400 hover:text-zinc-100 px-1.5 py-0.5 rounded hover:bg-zinc-800 cursor-pointer"
                          title={speakingMsgId === m.id ? "Stop speaking" : "Listen aloud"}
                        >
                          {speakingMsgId === m.id ? (
                            <>
                              <Square className="w-2.5 h-2.5 text-rose-400 fill-current" />
                              <span className="text-rose-300">Stop</span>
                            </>
                          ) : (
                            <>
                              <Volume2 className="w-3 h-3" />
                              <span>Listen</span>
                            </>
                          )}
                        </button>
                      </div>
                    )}
                    <p className="whitespace-pre-line">{m.content}</p>

                    {/* OpenCV Evidence Assessment Card if attached to turn */}
                    {m.evidenceAssessment && (
                      <div className="mt-2.5 pt-2 border-t border-zinc-800 text-[11px] space-y-1">
                        <div className="flex items-center space-x-2">
                          <span
                            className={`inline-flex items-center font-semibold px-1.5 py-0.5 rounded text-[10px] ${
                              m.evidenceAssessment.is_valid
                                ? "bg-emerald-950/60 text-emerald-300 border border-emerald-800/60"
                                : "bg-amber-950/60 text-amber-200 border border-amber-800/60"
                            }`}
                          >
                            {m.evidenceAssessment.is_valid ? (
                              <CheckCircle2 className="w-3 h-3 mr-1" />
                            ) : (
                              <AlertCircle className="w-3 h-3 mr-1" />
                            )}
                            {m.evidenceAssessment.quality_verdict}
                          </span>
                          <span className="text-zinc-400 text-[10px]">
                            Focus Score: {Math.round(m.evidenceAssessment.blur_score)}
                          </span>
                        </div>

                        {m.evidenceAssessment.has_exif_gps && (
                          <div className="flex items-center text-zinc-400 text-[10px]">
                            <MapPin className="w-3 h-3 mr-1 text-zinc-500" />
                            GPS Tagged: {m.evidenceAssessment.gps_latitude?.toFixed(4)}°N,{" "}
                            {m.evidenceAssessment.gps_longitude?.toFixed(4)}°E
                          </div>
                        )}

                        {!m.evidenceAssessment.is_valid && (
                          <div className="pt-1.5">
                            <button
                              type="button"
                              disabled={uploadingPhoto || loading}
                              onClick={() => fileInputRef.current?.click()}
                              className="inline-flex items-center space-x-1.5 bg-amber-950/60 hover:bg-amber-900/60 text-amber-200 border border-amber-700/60 text-[11px] font-semibold px-2.5 py-1 rounded-md transition-colors cursor-pointer disabled:opacity-50"
                            >
                              <Camera className="w-3 h-3" />
                              <span>
                                {language === "hi" ? "स्पष्ट फ़ोटो दोबारा अपलोड करें" : "Retake / Re-upload Photo"}
                              </span>
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>

                {/* Inline Legal Source Citation */}
                {m.citations && m.citations.length > 0 && (
                  <div className="max-w-xl bg-[#141923] border border-zinc-800 rounded-lg p-2.5 text-[11px] text-zinc-300 ml-0 mr-auto">
                    <span className="font-semibold text-zinc-200 block mb-1 flex items-center">
                      <FileCheck className="w-3.5 h-3.5 mr-1 text-zinc-400" />
                      {language === "hi" ? "आधिकारिक संदर्भ (Citizen Charter):" : "Official Legal Reference:"}
                    </span>
                    {m.citations.map((c, cIdx) => (
                      <div key={cIdx} className="flex items-center justify-between text-[11px] mt-0.5">
                        <span className="line-clamp-1 text-zinc-400">
                          {c.document_title} {c.heading_path && `(${c.heading_path})`}
                        </span>
                        {c.source_url && (
                          <a
                            href={c.source_url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-zinc-200 hover:text-white underline flex items-center ml-2 shrink-0 font-medium"
                          >
                            Source <ExternalLink className="w-2.5 h-2.5 ml-0.5" />
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })
        )}

        {/* Optional Proof Upload / Re-upload vs. Proceed Without Proof Actions */}
        {awaitingProof && !activeDraft && (
          <div className="max-w-2xl mx-auto my-2 p-3.5 bg-[#161a24] border border-amber-800/50 rounded-xl flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="text-xs text-amber-200/90">
              <span className="font-medium">
                {evidenceRejected
                  ? language === "hi"
                    ? "अपलोड की गई फ़ोटो अस्वीकार कर दी गई है। कृपया एक स्पष्ट फ़ोटो दोबारा अपलोड करें या बिना फ़ोटो के आगे बढ़ें।"
                    : "The uploaded photo was rejected due to poor quality. Please re-upload a clearer photo or proceed without one."
                  : language === "hi"
                  ? "प्रमाण जोड़ने से आपकी शिकायत की प्राथमिकता बढ़ जाती है।"
                  : "Uploading photo proof increases your complaint's priority."}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <button
                type="button"
                disabled={uploadingPhoto || loading}
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center space-x-1.5 bg-[#1f2736] hover:bg-[#283245] text-zinc-100 border border-zinc-700 text-xs font-semibold px-3.5 py-2 rounded-md transition-colors cursor-pointer disabled:opacity-50"
              >
                <Camera className="w-3.5 h-3.5 text-amber-300/85" />
                <span>
                  {evidenceRejected
                    ? language === "hi"
                      ? "फ़ोटो दोबारा अपलोड करें"
                      : "Re-upload Photo"
                    : language === "hi"
                    ? "फ़ोटो प्रमाण अपलोड करें"
                    : "Upload Proof Photo"}
                </span>
              </button>
              <button
                type="button"
                disabled={uploadingPhoto || loading}
                onClick={() =>
                  handleSendMessage(
                    language === "hi"
                      ? "नहीं, बिना फ़ोटो के ड्राफ्ट बनाएं"
                      : "No, proceed without photo"
                  )
                }
                className="inline-flex items-center space-x-1.5 bg-[#12161f] hover:bg-zinc-800 text-zinc-300 border border-zinc-800 text-xs font-medium px-3.5 py-2 rounded-md transition-colors cursor-pointer disabled:opacity-50"
              >
                <span>
                  {language === "hi" ? "नहीं, आगे बढ़ें" : "No, Proceed to Draft"}
                </span>
              </button>
            </div>
          </div>
        )}

        {/* Dedicated Single Active Complaint Petition Card (when formulated) */}
        {activeDraft && (
          <div className="max-w-2xl mx-auto my-2">
            <ComplaintDraftCard
              draft={activeDraft}
              onApproveAndSubmit={handleApproveAndSubmit}
              onOpenTracking={onOpenTracking}
              onConfirmResolved={handleConfirmResolved}
              onDeleteChat={onDeleteCase}
            />
          </div>
        )}

        {/* Real-time Status Indicators */}
        {voiceProcessing && (
          <div className="flex items-center space-x-2 text-xs text-zinc-300 bg-[#141923] border border-zinc-800 px-3 py-2 rounded-lg w-fit">
            <Loader2 className="w-3.5 h-3.5 animate-spin text-zinc-300" />
            <span>
              {language === "hi"
                ? "व्हिस्पर (Whisper) द्वारा आवाज़ का विश्लेषण किया जा रहा है..."
                : "Transcribing audio via Whisper engine..."}
            </span>
          </div>
        )}

        {uploadingPhoto && (
          <div className="flex items-center space-x-2 text-xs text-zinc-300 bg-[#141923] border border-zinc-800 px-3 py-2 rounded-lg w-fit">
            <Loader2 className="w-3.5 h-3.5 animate-spin text-zinc-300" />
            <span>
              {language === "hi"
                ? "फ़ोटो स्पष्टता और जीपीएस की जांच की जा रही है..."
                : "Evaluating photo sharpness and GPS coordinates..."}
            </span>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Hidden File Input for Native Mobile Camera & Photos */}
      <input
        type="file"
        ref={fileInputRef}
        onChange={handlePhotoSelect}
        accept="image/*"
        capture="environment"
        className="hidden"
      />

      {/* Bottom Bar: Dark Minimal Input Container (Concluded once submitted/resolved) */}
      <div className="p-3 sm:p-4 border-t border-zinc-800/90 bg-[#11151e] shrink-0">
        {activeDraft?.status === "submitted" || activeDraft?.status === "resolved" ? (
          <div className="flex items-center justify-center space-x-2 bg-[#141923] border border-emerald-800/50 text-emerald-200/90 rounded-lg px-4 py-2.5 text-xs max-w-3xl mx-auto">
            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
            <span>
              {language === "hi"
                ? "शिकायत सफलतापूर्वक दर्ज हो चुकी है — यह केस पूर्ण हो गया है। नई शिकायत के लिए बाईं ओर 'नया केस' चुनें।"
                : "Complaint registered — this case is concluded. Start a New Case from the sidebar for another issue."}
            </span>
          </div>
        ) : isRecording ? (
          /* Active Voice Recording Bar */
          <div className="flex items-center justify-between bg-[#171d28] border border-zinc-700 text-zinc-100 rounded-lg px-4 py-2.5 text-xs max-w-3xl mx-auto">
            <div className="flex items-center space-x-2.5">
              <span className="w-2.5 h-2.5 rounded-full bg-rose-400 animate-pulse" />
              <span className="font-medium">
                {language === "hi" ? "आवाज़ रिकॉर्ड हो रही है..." : "Recording voice..."}
              </span>
              <span className="font-mono text-zinc-400">({formatSeconds(recordingSeconds)})</span>
              {/* Live Microphone Level Meter */}
              <div
                className="w-20 h-2 bg-[#0b0e14] rounded-full overflow-hidden border border-zinc-700"
                title={`Mic input level: ${micLevel}%`}
              >
                <div
                  className={`h-full transition-all duration-75 ${
                    micLevel > 12 ? "bg-emerald-500/85" : "bg-amber-400/85"
                  }`}
                  style={{ width: `${Math.max(4, micLevel)}%` }}
                />
              </div>
              {recordingSeconds >= 2 && micLevel < 4 && (
                <span className="text-[10px] text-amber-300 hidden sm:inline">
                  {language === "hi" ? "माइक आवाज़ कम है" : "Low mic input"}
                </span>
              )}
            </div>

            <div className="flex items-center space-x-2">
              <button
                type="button"
                onClick={cancelRecording}
                className="p-1.5 text-zinc-400 hover:text-zinc-100 rounded hover:bg-zinc-800 transition-colors cursor-pointer"
                title="Cancel"
              >
                <X className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={stopRecording}
                className="flex items-center space-x-1.5 bg-zinc-200 hover:bg-white text-zinc-950 font-semibold px-3 py-1 rounded text-xs transition-colors cursor-pointer"
              >
                <Square className="w-3 h-3 fill-current" />
                <span>{language === "hi" ? "पूर्ण करें" : "Done"}</span>
              </button>
            </div>
          </div>
        ) : (
          /* Standard Dark Input Bar */
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSendMessage();
            }}
            className="flex items-center space-x-1.5 bg-[#161b25] border border-zinc-800 rounded-lg p-1.5 focus-within:border-zinc-600 transition-colors max-w-3xl mx-auto"
          >
            {/* Microphone Button */}
            <button
              type="button"
              onClick={startRecording}
              disabled={loading || uploadingPhoto || voiceProcessing}
              className="p-2 text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 rounded-md transition-colors cursor-pointer disabled:opacity-40 shrink-0"
              title={language === "hi" ? "माइक से बोलें (Whisper)" : "Speak grievance (Voice)"}
            >
              <Mic className="w-4 h-4" />
            </button>

            {/* Text Input */}
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder={
                language === "hi"
                  ? "समस्या का विवरण लिखें या माइक से बोलें..."
                  : "Type your grievance or tap mic to speak in Hindi/English..."
              }
              disabled={loading || uploadingPhoto || voiceProcessing}
              className="flex-1 text-xs px-2 py-1.5 bg-transparent focus:outline-hidden text-zinc-100 placeholder:text-zinc-500"
            />

            {/* Send Button */}
            <button
              type="submit"
              disabled={loading || !inputText.trim() || uploadingPhoto || voiceProcessing}
              className="bg-[#232b3b] hover:bg-[#2d374b] disabled:opacity-30 text-zinc-100 border border-zinc-700/80 p-2 rounded-md text-xs font-medium transition-colors cursor-pointer shrink-0"
              title="Send"
            >
              {loading ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Send className="w-3.5 h-3.5" />
              )}
            </button>
          </form>
        )}
      </div>
    </div>
  );
};
