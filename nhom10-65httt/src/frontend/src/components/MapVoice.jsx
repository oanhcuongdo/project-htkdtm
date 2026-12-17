// Điều khiển bản đồ bằng giọng nói: nghe lệnh (hoặc gõ), hiện chữ và đọc câu trả lời.
// Dùng Web Speech API có sẵn trong Chrome/Edge, không cần API key. Người phụ trách: Trịnh Thị Vân.
import React, { useEffect, useRef, useState } from 'react';
import { Mic, MicOff, Volume2, VolumeX } from 'lucide-react';

const Recognition = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null;
const synth = typeof window !== 'undefined' ? window.speechSynthesis : null;
const EXAMPLES = ['Đà Nẵng', 'Nơi đắt nhất', 'Khách sạn 5 sao', 'Trình chiếu', 'Xem tất cả'];
const ERRORS = {
  'not-allowed': 'Trình duyệt chưa được phép dùng micro. Bấm biểu tượng bên trái thanh địa chỉ để cho phép, hoặc gõ lệnh.',
  'service-not-allowed': 'Trình duyệt đang chặn nhận giọng nói. Hãy gõ lệnh.',
  'no-speech': 'Không nghe thấy gì. Bấm nút và nói lại.',
  'audio-capture': 'Không tìm thấy micro. Hãy kiểm tra micro hoặc gõ lệnh.',
  network: 'Nhận giọng nói cần có mạng. Hãy kiểm tra mạng hoặc gõ lệnh.',
};
const findVoice = () => synth?.getVoices().find((voice) => /^vi\b/i.test(voice.lang)) || null;

/** onCommand(text) thực hiện lệnh và trả về câu trả lời. */
export default function MapVoice({ onCommand }) {
  const recognitionRef = useRef(null);
  const commandRef = useRef(onCommand);
  commandRef.current = onCommand;
  const [listening, setListening] = useState(false);
  const [heard, setHeard] = useState('');
  const [reply, setReply] = useState('');
  const [draft, setDraft] = useState('');
  const [speak, setSpeak] = useState(true);
  const [voice, setVoice] = useState(findVoice);
  const [speechNote, setSpeechNote] = useState('');
  const speakRef = useRef(true);
  const utteranceRef = useRef(null);
  const timerRef = useRef(null);

  useEffect(() => {
    if (!synth) return undefined;
    const update = () => setVoice(findVoice());
    update();
    synth.addEventListener?.('voiceschanged', update);
    return () => { synth.removeEventListener?.('voiceschanged', update); window.clearTimeout(timerRef.current); synth.cancel(); };
  }, []);
  useEffect(() => () => recognitionRef.current?.abort(), []);

  function stopSpeaking() {
    window.clearTimeout(timerRef.current);
    utteranceRef.current = null;
    if (synth && (synth.speaking || synth.pending)) synth.cancel();
  }

  // Chờ một nhịp trước khi đọc: Chrome bỏ qua speak() gọi ngay sau cancel(),
  // còn tai nghe bluetooth cần thời gian chuyển từ chế độ micro về chế độ nghe.
  function say(text, delay = 200) {
    stopSpeaking();
    setSpeechNote('');
    if (!speakRef.current || !voice || !text) return;
    timerRef.current = window.setTimeout(() => {
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.voice = voice;
      utterance.lang = voice.lang;
      let started = false;
      const isCurrent = () => utteranceRef.current === utterance;
      const failed = () => isCurrent() && setSpeechNote('Giọng đọc chưa phát được. Kiểm tra loa hoặc tai nghe rồi bấm “Đọc lại”, hoặc dùng Microsoft Edge.');
      utterance.onstart = () => { started = true; if (isCurrent()) setSpeechNote(''); };
      utterance.onerror = (event) => { if (!['interrupted', 'canceled'].includes(event.error)) failed(); };
      utteranceRef.current = utterance; // giữ tham chiếu để Chrome không hủy câu đang đọc
      synth.resume();
      synth.speak(utterance);
      timerRef.current = window.setTimeout(() => { if (!started) failed(); }, 4000);
    }, delay);
  }

  function run(text, delay) {
    const command = text.trim();
    if (!command) return;
    setHeard(command);
    const answer = commandRef.current(command);
    setReply(answer);
    say(answer, delay);
  }

  function toggleListening() {
    if (listening) { recognitionRef.current?.stop(); return; }
    stopSpeaking(); // không để micro nghe lại giọng đọc của web
    const recognition = new Recognition();
    recognition.lang = 'vi-VN';
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;
    let finalText = '';
    recognition.onresult = (event) => {
      const results = [...event.results];
      setHeard(results.map((result) => result[0].transcript).join(' '));
      finalText = results.filter((result) => result.isFinal).map((result) => result[0].transcript).join(' ');
    };
    recognition.onerror = (event) => { if (event.error !== 'aborted') setReply(ERRORS[event.error] || 'Không nhận được giọng nói. Hãy thử lại hoặc gõ lệnh.'); };
    recognition.onend = () => {
      if (recognitionRef.current !== recognition) return;
      recognitionRef.current = null;
      setListening(false);
      if (finalText) run(finalText, 900);
    };
    recognitionRef.current = recognition;
    setHeard('');
    setReply('');
    try {
      recognition.start();
      setListening(true);
    } catch {
      recognitionRef.current = null;
      setReply('Không mở được micro. Hãy thử lại hoặc gõ lệnh.');
    }
  }

  function toggleSpeak() {
    if (speak) stopSpeaking();
    speakRef.current = !speak;
    setSpeak(!speak);
  }

  return <section className="map-voice" aria-label="Điều khiển bản đồ bằng giọng nói">
    <div className="map-voice-row">
      {Recognition && <button type="button" className={`map-mic ${listening ? 'listening' : ''}`} aria-pressed={listening} onClick={toggleListening}>
        {listening ? <><MicOff size={16} />Đang nghe, bấm để dừng</> : <><Mic size={16} />Nói lệnh</>}
      </button>}
      <form onSubmit={(event) => { event.preventDefault(); run(draft); setDraft(''); }}>
        <input value={draft} onChange={(event) => setDraft(event.target.value)} placeholder="Hoặc gõ lệnh, ví dụ: Huế" aria-label="Gõ lệnh cho bản đồ" maxLength={120} />
      </form>
      <div className="map-voice-examples">{EXAMPLES.map((example) => <button type="button" key={example} onClick={() => run(example)}>{example}</button>)}</div>
      {voice && <button type="button" className="icon-button" aria-pressed={speak} aria-label={speak ? 'Tắt giọng đọc' : 'Bật giọng đọc'} title={speak ? 'Tắt giọng đọc' : 'Bật giọng đọc'} onClick={toggleSpeak}>{speak ? <Volume2 size={16} /> : <VolumeX size={16} />}</button>}
    </div>
    <div className="map-voice-result" role="status">
      {heard && <span>Bạn: “{heard}”</span>}
      {reply && <b>{reply}</b>}
      {reply && voice && speak && !listening && <button type="button" className="map-replay" onClick={() => say(reply)}><Volume2 size={13} />Đọc lại</button>}
      {speechNote && <small>{speechNote}</small>}
      {!heard && !reply && <small>{Recognition ? 'Bấm “Nói lệnh” rồi nói tên điểm đến.' : 'Trình duyệt này chưa hỗ trợ nghe giọng nói. Hãy dùng Chrome hoặc Edge, hoặc gõ lệnh.'}{!voice && ' Máy chưa có giọng đọc tiếng Việt nên chỉ hiện chữ; mở bằng Microsoft Edge thường sẽ có.'}</small>}
    </div>
  </section>;
}
