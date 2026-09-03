import React, { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { VideoUploadDropzone } from '../components/upload/VideoUploadDropzone';
import { VideoPreviewCard } from '../components/upload/VideoPreviewCard';
import { LanguageSelector } from '../components/upload/LanguageSelector';
import { PrimaryButton } from '../components/common/PrimaryButton';
import { AVAILABLE_LANGUAGES, ORIGINAL_LANGUAGES } from '../data/languages';
import { Mic, Globe2, AudioWaveform, Heart, Rocket, ChevronDown, Sparkles } from 'lucide-react';
import type { TargetVoiceSetting } from '../types/voice';
import type { SelectedVideoFile } from '../types/video';
import { createVideo } from '../api/videos';
import { startProcessing } from '../api/processing';

export const CreateVideoPage: React.FC = () => {
  const navigate = useNavigate();

  const [selectedFile, setSelectedFile] = useState<SelectedVideoFile | null>(null);

  const [videoTitle, setVideoTitle] = useState('');
  const [originalLangCode, setOriginalLangCode] = useState('auto');
  const [selectedLangId, setSelectedLangId] = useState('vi');
  const [generateSubtitles, setGenerateSubtitles] = useState(true);
  const [voiceSettings, setVoiceSettings] = useState<Record<string, TargetVoiceSetting>>({
    vi: { voiceId: '', speechRate: 0 },
  });
  const submittingRef = useRef(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const voicesReady = Boolean(voiceSettings[selectedLangId]?.voiceId);

  const handleSelectLanguage = (id: string) => {
    if (originalLangCode !== 'auto' && id === originalLangCode) {
      setError('Ngôn ngữ đích phải khác ngôn ngữ nguồn.');
      return;
    }
    setSelectedLangId(id);
    setError('');
  };

  const handleStartProcessing = async () => {
    if (submittingRef.current) return;
    if (!selectedFile || !videoTitle.trim()) {
      setError('Vui lòng chọn video và nhập tên video.');
      return;
    }
    if (!voicesReady) {
      setError('Chưa thể xử lý: vui lòng chờ tải và chọn giọng đọc cho ngôn ngữ đích.');
      return;
    }
    submittingRef.current = true;
    setSubmitting(true);
    setError('');
    try {
      const created = await createVideo(
        selectedFile.file,
        videoTitle.trim(),
        originalLangCode,
        [selectedLangId],
        voiceSettings,
        generateSubtitles,
      );
      await startProcessing(created.id);
      URL.revokeObjectURL(selectedFile.previewUrl);
      navigate(`/processing/${created.id}`);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : 'Không thể tạo video. Vui lòng thử lại.',
      );
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-8 pb-12 animate-fade-in">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Left Column: Hero & Features */}
        <div className="lg:col-span-5 space-y-6">
          {/* Step Tag */}
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-indigo-50 border border-indigo-100 text-indigo-600 text-xs font-bold uppercase tracking-wider">
            <Sparkles className="w-3.5 h-3.5" />
            <span>BƯỚC 1</span>
          </div>

          {/* Heading */}
          <div className="space-y-2">
            <h1 className="text-3xl sm:text-4xl font-extrabold text-slate-900 leading-tight">
              Tạo video <span className="text-indigo-600">đa ngôn ngữ</span> bằng AI ✨
            </h1>
            <p className="text-slate-600 text-xs sm:text-sm leading-relaxed font-medium">
              Upload video về văn hóa, du lịch Việt Nam. AI sẽ tự động chuyển lời nói, dịch nội dung và tạo giọng thuyết minh cùng phụ đề theo ngôn ngữ bạn chọn.
            </p>
          </div>

          {/* AI Pipeline Features List */}
          <div className="space-y-3 pt-1">
            <div className="flex items-start gap-3.5 p-4 rounded-2xl bg-white border border-slate-100 shadow-xs hover:shadow-sm transition-shadow">
              <div className="p-3 rounded-xl bg-purple-50 text-purple-600">
                <Mic className="w-5 h-5" />
              </div>
              <div>
                <h4 className="font-bold text-slate-800 text-sm">
                  Nhận dạng giọng nói
                </h4>
                <p className="text-xs text-slate-500 mt-0.5">
                  AI tự nhận diện hoặc dùng ngôn ngữ nguồn bạn chọn để chuyển lời nói thành văn bản.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3.5 p-4 rounded-2xl bg-white border border-slate-100 shadow-xs hover:shadow-sm transition-shadow">
              <div className="p-3 rounded-xl bg-emerald-50 text-emerald-600">
                <Globe2 className="w-5 h-5" />
              </div>
              <div>
                <h4 className="font-bold text-slate-800 text-sm">
                  Dịch đa ngôn ngữ
                </h4>
                <p className="text-xs text-slate-500 mt-0.5">
                  Dịch nội dung sang nhiều ngôn ngữ quốc tế một cách tự nhiên.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3.5 p-4 rounded-2xl bg-white border border-slate-100 shadow-xs hover:shadow-sm transition-shadow">
              <div className="p-3 rounded-xl bg-amber-50 text-amber-600">
                <AudioWaveform className="w-5 h-5" />
              </div>
              <div>
                <h4 className="font-bold text-slate-800 text-sm">
                  Tạo giọng thuyết minh AI
                </h4>
                <p className="text-xs text-slate-500 mt-0.5">
                  Tạo giọng đọc truyền cảm tự nhiên như người thật theo ngôn ngữ bạn chọn.
                </p>
              </div>
            </div>
          </div>

          {/* Bottom Cultural Promo Box (Bright Purple Gradient) */}
          <div className="rounded-2xl bg-gradient-to-r from-indigo-600 via-violet-600 to-purple-600 p-6 text-white shadow-md shadow-indigo-500/15">
            <div className="space-y-2">
              <div className="flex items-center gap-2 font-bold text-sm">
                <Heart className="w-4 h-4 text-rose-300 fill-current" />
                <span>Giữ gìn và lan tỏa văn hóa Việt</span>
              </div>
              <p className="text-xs text-indigo-100 leading-relaxed font-medium">
                Công nghệ AI tiên tiến giúp truyền tải câu chuyện văn hóa, danh lam thắng cảnh Việt Nam đến gần hơn với bạn bè quốc tế qua mọi ngôn ngữ.
              </p>
            </div>
          </div>
        </div>

        {/* Right Column: Upload & Options Form Card */}
        <div className="lg:col-span-7">
          <div className="rounded-3xl bg-white border border-slate-100 p-6 sm:p-8 shadow-sm space-y-6">
            {/* Section 1: Upload Video */}
            <div className="space-y-3">
              <h3 className="text-sm sm:text-base font-extrabold text-slate-900 flex items-center gap-2">
                <span className="w-6 h-6 rounded-full bg-indigo-50 text-indigo-600 text-xs flex items-center justify-center font-bold">1</span>
                <span>Tải lên video của bạn</span>
              </h3>

              {!selectedFile ? (
                <VideoUploadDropzone
                  onSelectFile={(file) => {
                    setSelectedFile(file);
                    setVideoTitle(file.name.replace(/\.[^.]+$/, ''));
                    setError('');
                  }}
                  onError={setError}
                />
              ) : (
                <VideoPreviewCard
                  fileName={selectedFile.name}
                  fileSize={selectedFile.size}
                  duration={selectedFile.duration}
                  previewUrl={selectedFile.previewUrl}
                  onRemove={() => {
                    URL.revokeObjectURL(selectedFile.previewUrl);
                    setSelectedFile(null);
                  }}
                />
              )}
            </div>

            {/* Section 2: Video Details */}
            <div className="space-y-3 pt-3 border-t border-slate-100">
              <h3 className="text-sm sm:text-base font-extrabold text-slate-900 flex items-center gap-2">
                <span className="w-6 h-6 rounded-full bg-indigo-50 text-indigo-600 text-xs flex items-center justify-center font-bold">2</span>
                <span>Thông tin video</span>
              </h3>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {/* Title Input */}
                <div className="sm:col-span-2 space-y-1">
                  <label className="text-xs font-bold text-slate-700">
                    Tên video
                  </label>
                  <input
                    type="text"
                    value={videoTitle}
                    onChange={(e) => setVideoTitle(e.target.value)}
                    placeholder="VD: Khám phá Phố cổ Hội An – Thành phố di sản"
                    className="w-full px-4 py-2.5 rounded-xl border border-slate-200 bg-white text-slate-800 text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-indigo-500 shadow-xs"
                  />
                </div>

                {/* Original Language Dropdown */}
                <div className="space-y-1">
                  <label className="text-xs font-bold text-slate-700">
                    Ngôn ngữ gốc
                  </label>
                  <div className="relative">
                    <select
                      value={originalLangCode}
                      onChange={(e) => {
                        const nextSource = e.target.value;
                        setOriginalLangCode(nextSource);
                        if (nextSource !== 'auto') {
                          if (nextSource === selectedLangId) {
                            const replacement = AVAILABLE_LANGUAGES.find(
                              (language) => language.code !== nextSource,
                            );
                            if (replacement) setSelectedLangId(replacement.code);
                          }
                        }
                      }}
                      className="w-full appearance-none px-4 py-2.5 pr-8 rounded-xl border border-slate-200 bg-white text-slate-800 text-xs font-bold focus:outline-none focus:ring-2 focus:ring-indigo-500 shadow-xs cursor-pointer"
                    >
                      {ORIGINAL_LANGUAGES.map((lang) => (
                        <option key={lang.code} value={lang.code}>
                          {lang.flag} {lang.name}
                        </option>
                      ))}
                    </select>
                    <ChevronDown className="w-4 h-4 text-slate-400 absolute right-3 top-3 pointer-events-none" />
                  </div>
                </div>
              </div>
            </div>

            {/* Section 3: Select Target Languages */}
            <div className="space-y-3 pt-3 border-t border-slate-100">
              <div className="flex items-center justify-between">
                <h3 className="text-sm sm:text-base font-extrabold text-slate-900 flex items-center gap-2">
                  <span className="w-6 h-6 rounded-full bg-indigo-50 text-indigo-600 text-xs flex items-center justify-center font-bold">3</span>
                  <span>Chọn ngôn ngữ thuyết minh muốn tạo</span>
                </h3>
                <span className="text-xs font-semibold text-indigo-600">
                  1 ngôn ngữ mỗi lần
                </span>
              </div>

              <LanguageSelector
                selectedLanguageId={selectedLangId}
                onSelectLanguage={handleSelectLanguage}
                excludedLanguageId={originalLangCode === 'auto' ? undefined : originalLangCode}
                generateSubtitles={generateSubtitles}
                onToggleSubtitles={setGenerateSubtitles}
                voiceSettings={voiceSettings}
                onVoiceSettingChange={(languageId, value) =>
                  setVoiceSettings((current) => ({ ...current, [languageId]: value }))
                }
              />
            </div>

            {/* CTA Button */}
            <div className="pt-3 border-t border-slate-100 space-y-2">
              <PrimaryButton
                fullWidth
                size="lg"
                onClick={handleStartProcessing}
                isLoading={submitting}
                disabled={!selectedFile || !videoTitle.trim() || !voicesReady}
                icon={<Rocket className="w-4 h-4" />}
                className="rounded-xl shadow-md shadow-indigo-500/20 py-3"
              >
                {submitting ? 'ĐANG TẢI VIDEO...' : '🚀 BẮT ĐẦU XỬ LÝ'}
              </PrimaryButton>

              {error && (
                <p className="text-center text-xs font-semibold text-rose-600">{error}</p>
              )}

              {!voicesReady && !error && (
                <p className="text-center text-xs font-semibold text-rose-600">
                  Cần tải được giọng Azure cho ngôn ngữ đích trước khi xử lý.
                </p>
              )}

              <p className="text-center text-[11px] text-slate-400 font-medium">
                Quá trình xử lý AI có thể mất từ vài phút tùy thuộc vào độ dài video.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
