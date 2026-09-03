import React, { useState, useRef, useEffect } from 'react';
import { Play, Pause, Volume2, VolumeX, Maximize, Volume1, Radio } from 'lucide-react';

interface VideoPlayerProps {
  src: string;
  poster?: string;
  activeAudioLangName: string;
  activeAudioLangFlag: string;
  subtitleUrl?: string;
  activeSubtitleLangName?: string;
}

export const VideoPlayer: React.FC<VideoPlayerProps> = ({
  src,
  poster,
  activeAudioLangName,
  activeAudioLangFlag,
  subtitleUrl,
  activeSubtitleLangName,
}) => {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(255);
  const [volume, setVolume] = useState(0.8);
  const [isMuted, setIsMuted] = useState(false);

  const togglePlay = () => {
    if (videoRef.current) {
      if (isPlaying) {
        videoRef.current.pause();
      } else {
        videoRef.current.play().catch(() => {});
      }
    }
  };

  const handleTimeUpdate = () => {
    if (videoRef.current) {
      setCurrentTime(videoRef.current.currentTime);
    }
  };

  const handleLoadedMetadata = () => {
    if (videoRef.current) {
      setDuration(videoRef.current.duration || 255);
    }
  };

  const handleSeek = (e: React.ChangeEvent<HTMLInputElement>) => {
    const time = parseFloat(e.target.value);
    setCurrentTime(time);
    if (videoRef.current) {
      videoRef.current.currentTime = time;
    }
  };

  const handleVolumeChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = parseFloat(e.target.value);
    setVolume(val);
    if (videoRef.current) {
      videoRef.current.volume = val;
      setIsMuted(val === 0);
    }
  };

  const toggleMute = () => {
    if (videoRef.current) {
      const newMuteState = !isMuted;
      setIsMuted(newMuteState);
      videoRef.current.muted = newMuteState;
    }
  };

  const toggleFullscreen = () => {
    if (videoRef.current) {
      if (document.fullscreenElement) {
        document.exitFullscreen();
      } else {
        videoRef.current.requestFullscreen().catch(() => {});
      }
    }
  };

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !src) return;
    const restoreTime = video.currentTime;
    const shouldResume = !video.paused && !video.ended;
    const restorePlayback = () => {
      if (Number.isFinite(video.duration)) {
        video.currentTime = Math.min(restoreTime, Math.max(0, video.duration - 0.05));
      }
      if (shouldResume) {
        void video.play().catch(() => {});
      }
    };
    video.addEventListener('loadedmetadata', restorePlayback, { once: true });
    video.src = src;
    video.load();
    return () => video.removeEventListener('loadedmetadata', restorePlayback);
  }, [src]);

  return (
    <div className="relative group w-full rounded-2xl overflow-hidden bg-slate-950 shadow-md border border-slate-800">
      {/* Video Stream */}
      <video
        ref={videoRef}
        poster={poster}
        onTimeUpdate={handleTimeUpdate}
        onLoadedMetadata={handleLoadedMetadata}
        onClick={togglePlay}
        onPlay={() => setIsPlaying(true)}
        onPause={() => setIsPlaying(false)}
        playsInline
        className="w-full h-auto aspect-video object-cover cursor-pointer"
      >
        {subtitleUrl && (
          <track
            key={subtitleUrl}
            kind="subtitles"
            src={subtitleUrl}
            srcLang="und"
            label={activeSubtitleLangName ?? 'Subtitles'}
            default
            onLoad={(event) => {
              event.currentTarget.track.mode = 'showing';
            }}
          />
        )}
      </video>

      {/* Floating Active Audio Track Badge */}
      <div className="absolute top-3 left-3 z-20 flex items-center gap-2 px-3 py-1 rounded-lg bg-slate-900/90 border border-slate-800 text-white text-xs font-semibold shadow-xs">
        <Radio className="w-3.5 h-3.5 text-emerald-400" />
        <span>Đang phát thuyết minh:</span>
        <span className="flex items-center gap-1 font-bold text-indigo-400">
          <span>{activeAudioLangFlag}</span>
          <span>{activeAudioLangName}</span>
        </span>
      </div>

      {/* Custom Control Bar */}
      <div className="absolute bottom-0 left-0 right-0 z-30 bg-slate-950/90 p-3">
        {/* Timeline Scrubber */}
        <input
          type="range"
          min="0"
          max={duration || 100}
          value={currentTime}
          onChange={handleSeek}
          className="w-full h-1 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-indigo-500 mb-2"
        />

        <div className="flex items-center justify-between gap-4 text-white">
          <div className="flex items-center gap-3">
            {/* Play/Pause Button */}
            <button
              type="button"
              onClick={togglePlay}
              className="p-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white transition-colors focus:outline-none"
            >
              {isPlaying ? <Pause className="w-4 h-4 fill-current" /> : <Play className="w-4 h-4 fill-current ml-0.5" />}
            </button>

            {/* Time display */}
            <div className="text-xs font-mono text-slate-300">
              <span>{formatTime(currentTime)}</span> / <span>{formatTime(duration)}</span>
            </div>

            {/* Volume control */}
            <div className="flex items-center gap-2 pl-2 border-l border-slate-800">
              <button type="button" onClick={toggleMute} className="text-slate-300 hover:text-white">
                {isMuted || volume === 0 ? (
                  <VolumeX className="w-4 h-4 text-rose-400" />
                ) : volume < 0.5 ? (
                  <Volume1 className="w-4 h-4" />
                ) : (
                  <Volume2 className="w-4 h-4" />
                )}
              </button>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={isMuted ? 0 : volume}
                onChange={handleVolumeChange}
                className="w-14 h-1 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-indigo-500"
              />
            </div>
          </div>

          {/* Fullscreen button */}
          <button
            type="button"
            onClick={toggleFullscreen}
            className="p-1 text-slate-300 hover:text-white rounded hover:bg-slate-800 transition-colors"
            title="Toàn màn hình"
          >
            <Maximize className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
};
