import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import {
  Bot,
  Headphones,
  Loader2,
  Mic,
  MicOff,
  Pause,
  Send,
  User,
  Volume2,
} from "lucide-react";

type Role = "user" | "assistant";

type ChatMessage = {
  role: Role;
  content: string;
};

const openingMessages: ChatMessage[] = [
  {
    role: "assistant",
    content:
      "சமாதானம் உங்களுக்கு. தமிழ் கத்தோலிக்க விவிலியம் பற்றி கேளுங்கள், அல்லது மைக்கில் பேசுங்கள்.",
  },
];

const quickPrompts = [
  "திருப்பாடல்கள் 23 ஐ எளிதாக விளக்குங்கள்",
  "மன்னிப்பு பற்றி இயேசு என்ன கற்பிக்கிறார்?",
  "கவலைக்கான விவிலிய வசனங்கள் தருங்கள்",
  "உரோமையர் 8 ஐ படிக்க உதவுங்கள்",
];

function classNames(...values: Array<string | false | null | undefined>) {
  return values.filter(Boolean).join(" ");
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>(openingMessages);
  const [draft, setDraft] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [status, setStatus] = useState("");
  const [autoSpeak, setAutoSpeak] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(() =>
    localStorage.getItem("bible-ai-session-id"),
  );
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const transcriptEndRef = useRef<HTMLDivElement | null>(null);

  const apiMessages = useMemo(
    () => messages.filter((message) => message.content.trim()),
    [messages],
  );

  useEffect(() => {
    transcriptEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isSending]);

  async function submitMessage(content: string) {
    const trimmed = content.trim();
    if (!trimmed || isSending) return;

    const nextMessages = [...apiMessages, { role: "user" as const, content: trimmed }];
    setMessages(nextMessages);
    setDraft("");
    setIsSending(true);
    setStatus("");

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          messages: nextMessages,
          session_id: sessionId,
          language: "ta",
        }),
      });

      if (!response.ok) {
        const error = await response.json().catch(() => null);
        throw new Error(error?.detail || "Bible AI பதில் அளிக்க முடியவில்லை.");
      }

      const data = (await response.json()) as { answer: string; session_id: string };
      setSessionId(data.session_id);
      localStorage.setItem("bible-ai-session-id", data.session_id);
      const assistantMessage = { role: "assistant" as const, content: data.answer };
      setMessages((current) => [...current, assistantMessage]);
      if (autoSpeak) {
        await speak(data.answer);
      }
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "ஏதோ தவறு ஏற்பட்டது.";
      setStatus(message);
    } finally {
      setIsSending(false);
    }
  }

  async function speak(text: string) {
    if (!text.trim()) return;
    setIsSpeaking(true);
    setStatus("");

    try {
      audioRef.current?.pause();
      const response = await fetch("/api/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });

      if (!response.ok) {
        const error = await response.json().catch(() => null);
        throw new Error(error?.detail || "குரல் பதில் இயங்கவில்லை.");
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audioRef.current = audio;
      audio.onended = () => {
        URL.revokeObjectURL(url);
        setIsSpeaking(false);
      };
      audio.onerror = () => {
        URL.revokeObjectURL(url);
        setIsSpeaking(false);
        setStatus("ஒலி இயக்க முடியவில்லை.");
      };
      await audio.play();
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "குரல் பதில் இயங்கவில்லை.";
      setStatus(message);
      setIsSpeaking(false);
    }
  }

  async function toggleRecording() {
    if (isRecording) {
      mediaRecorderRef.current?.stop();
      setIsRecording(false);
      return;
    }

    setStatus("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        await sendRecordingForTranscription();
      };

      recorder.start();
      setIsRecording(true);
    } catch {
      setStatus("மைக்கைப் பயன்படுத்த அனுமதி கிடைக்கவில்லை.");
    }
  }

  async function sendRecordingForTranscription() {
    const blob = new Blob(chunksRef.current, { type: "audio/webm" });
    if (!blob.size) return;

    setStatus("கேட்கிறது...");
    try {
      const formData = new FormData();
      formData.append("file", blob, "voice.webm");
      const response = await fetch("/api/transcribe", {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        const error = await response.json().catch(() => null);
        throw new Error(error?.detail || "குரலை எழுத்தாக மாற்ற முடியவில்லை.");
      }

      const data = (await response.json()) as { text: string };
      setStatus("");
      if (data.text.trim()) {
        await submitMessage(data.text);
      } else {
        setStatus("பேச்சு கண்டறியப்படவில்லை.");
      }
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "குரலை எழுத்தாக மாற்ற முடியவில்லை.";
      setStatus(message);
    }
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitMessage(draft);
  }

  function stopAudio() {
    audioRef.current?.pause();
    setIsSpeaking(false);
  }

  return (
    <main className="min-h-screen bg-parchment text-ink">
      <div className="mx-auto flex min-h-screen w-full max-w-6xl flex-col px-4 py-4 sm:px-6 lg:px-8">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-black/10 pb-4">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-md bg-cedar text-white shadow-sm">
              <Bot size={24} aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-2xl font-semibold tracking-normal">Bible AI</h1>
              <p className="text-sm text-black/60">தமிழ் கத்தோலிக்க விவிலிய உதவி</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setAutoSpeak((value) => !value)}
              className={classNames(
                "inline-flex h-10 items-center gap-2 rounded-md border px-3 text-sm font-medium transition",
                autoSpeak
                  ? "border-cedar bg-cedar text-white"
                  : "border-black/15 bg-white text-black/70 hover:bg-black/5",
              )}
              title="குரல் பதிலை மாற்று"
              aria-pressed={autoSpeak}
            >
              <Headphones size={18} aria-hidden="true" />
              <span>குரல்</span>
            </button>
            <button
              type="button"
              onClick={isSpeaking ? stopAudio : undefined}
              disabled={!isSpeaking}
              className="inline-flex h-10 w-10 items-center justify-center rounded-md border border-black/15 bg-white text-black/70 transition hover:bg-black/5 disabled:cursor-not-allowed disabled:opacity-45"
              title="ஒலியை நிறுத்து"
            >
              <Pause size={18} aria-hidden="true" />
            </button>
          </div>
        </header>

        <section className="grid flex-1 gap-4 py-4 lg:grid-cols-[280px_minmax(0,1fr)]">
          <aside className="hidden border-r border-black/10 pr-4 lg:block">
            <div className="space-y-2">
              {quickPrompts.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => void submitMessage(prompt)}
                  className="w-full rounded-md border border-black/10 bg-white px-3 py-3 text-left text-sm leading-5 text-black/75 transition hover:border-cedar hover:text-cedar disabled:opacity-50"
                  disabled={isSending}
                >
                  {prompt}
                </button>
              ))}
            </div>
          </aside>

          <div className="flex min-h-[calc(100vh-132px)] flex-col overflow-hidden rounded-md border border-black/10 bg-white shadow-sm">
            <div className="flex-1 overflow-y-auto px-3 py-4 sm:px-5">
              <div className="space-y-4">
                {messages.map((message, index) => (
                  <article
                    key={`${message.role}-${index}`}
                    className={classNames(
                      "flex gap-3",
                      message.role === "user" && "justify-end",
                    )}
                  >
                    {message.role === "assistant" && (
                      <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-cedar/10 text-cedar">
                        <Bot size={18} aria-hidden="true" />
                      </div>
                    )}

                    <div
                      className={classNames(
                        "max-w-[84%] rounded-md px-4 py-3 text-sm leading-6 sm:max-w-[72%]",
                        message.role === "user"
                          ? "bg-wine text-white"
                          : "bg-parchment text-black/80",
                      )}
                    >
                      <p className="whitespace-pre-wrap">{message.content}</p>
                      {message.role === "assistant" && index > 0 && (
                        <button
                          type="button"
                          onClick={() => void speak(message.content)}
                          className="mt-3 inline-flex h-8 items-center gap-2 rounded-md border border-black/10 bg-white px-2 text-xs font-medium text-black/60 transition hover:text-cedar"
                          title="இந்த பதிலை கேள்"
                        >
                          <Volume2 size={15} aria-hidden="true" />
                          <span>கேள்</span>
                        </button>
                      )}
                    </div>

                    {message.role === "user" && (
                      <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-wine/10 text-wine">
                        <User size={18} aria-hidden="true" />
                      </div>
                    )}
                  </article>
                ))}

                {isSending && (
                  <div className="flex items-center gap-3 text-sm text-black/55">
                    <Loader2 className="animate-spin" size={18} aria-hidden="true" />
                    <span>Bible AI சிந்திக்கிறது...</span>
                  </div>
                )}
                <div ref={transcriptEndRef} />
              </div>
            </div>

            {status && (
              <div className="border-t border-gold/30 bg-gold/10 px-4 py-2 text-sm text-black/70">
                {status}
              </div>
            )}

            <form onSubmit={onSubmit} className="border-t border-black/10 bg-white p-3">
              <div className="flex items-end gap-2">
                <textarea
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  rows={1}
                  placeholder="வசனம், தலைப்பு, அல்லது வாழ்க்கை கேள்வி பற்றி கேளுங்கள்..."
                  className="max-h-36 min-h-12 flex-1 resize-none rounded-md border border-black/15 bg-parchment px-3 py-3 text-sm leading-5 outline-none transition placeholder:text-black/40 focus:border-cedar focus:bg-white"
                  onKeyDown={(event) => {
                    if (event.key === "Enter" && !event.shiftKey) {
                      event.preventDefault();
                      void submitMessage(draft);
                    }
                  }}
                />
                <button
                  type="button"
                  onClick={() => void toggleRecording()}
                  className={classNames(
                    "flex h-12 w-12 shrink-0 items-center justify-center rounded-md text-white transition",
                    isRecording
                      ? "bg-wine hover:bg-wine/90"
                      : "bg-cedar hover:bg-cedar/90",
                  )}
                  title={isRecording ? "பதிவை நிறுத்து" : "பதிவை தொடங்கு"}
                >
                  {isRecording ? (
                    <MicOff size={20} aria-hidden="true" />
                  ) : (
                    <Mic size={20} aria-hidden="true" />
                  )}
                </button>
                <button
                  type="submit"
                  disabled={!draft.trim() || isSending}
                  className="flex h-12 w-12 shrink-0 items-center justify-center rounded-md bg-ink text-white transition hover:bg-black disabled:cursor-not-allowed disabled:opacity-45"
                  title="அனுப்பு"
                >
                  {isSending ? (
                    <Loader2 className="animate-spin" size={20} aria-hidden="true" />
                  ) : (
                    <Send size={20} aria-hidden="true" />
                  )}
                </button>
              </div>
            </form>
          </div>
        </section>
      </div>
    </main>
  );
}
