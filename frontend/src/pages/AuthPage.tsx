import React, { useState } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { LockKeyhole, Mail, Sparkles, UserRound } from 'lucide-react';
import { Logo } from '../components/common/Logo';
import { useAuth } from '../auth/authContext';

interface AuthPageProps {
  mode: 'login' | 'register';
}

export const AuthPage: React.FC<AuthPageProps> = ({ mode }) => {
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  if (user) return <Navigate to="/create" replace />;

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (submitting) return;
    setSubmitting(true);
    setError('');
    try {
      if (mode === 'register') await register(email, password, displayName);
      else await login(email, password);
      const state = location.state as { from?: string } | null;
      navigate(state?.from ?? '/create', { replace: true });
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Không thể đăng nhập.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 grid lg:grid-cols-2">
      <div className="hidden lg:flex flex-col justify-between bg-gradient-to-br from-indigo-700 via-violet-700 to-purple-700 p-12 text-white">
        <Logo />
        <div className="max-w-lg space-y-5">
          <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-4 py-2 text-xs font-bold"><Sparkles className="h-4 w-4" /> PolyVoice AI</div>
          <h1 className="text-4xl font-black leading-tight">Video của bạn, ở mọi thiết bị.</h1>
          <p className="text-sm leading-7 text-indigo-100">Đăng nhập để lưu lịch sử xử lý, quản lý video và tiếp tục công việc trên máy tính hoặc điện thoại khác.</p>
        </div>
        <p className="text-xs text-indigo-200">Dữ liệu được lưu trên PostgreSQL của PolyVoice AI.</p>
      </div>
      <div className="flex items-center justify-center p-5 sm:p-10">
        <div className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-7 sm:p-9 shadow-xl shadow-slate-200/50">
          <div className="lg:hidden mb-8"><Logo /></div>
          <h2 className="text-2xl font-black text-slate-900">{mode === 'login' ? 'Chào mừng trở lại' : 'Tạo tài khoản'}</h2>
          <p className="mt-2 text-sm text-slate-500">{mode === 'login' ? 'Đăng nhập để xem video của bạn.' : 'Tài khoản đầu tiên sẽ nhận lịch sử video cũ hiện có.'}</p>
          <form onSubmit={submit} className="mt-7 space-y-4">
            {mode === 'register' && (
              <label className="block space-y-1.5 text-xs font-bold text-slate-700">
                <span>Tên hiển thị</span>
                <div className="relative"><UserRound className="absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" /><input value={displayName} onChange={(event) => setDisplayName(event.target.value)} required maxLength={100} className="w-full rounded-xl border border-slate-200 py-3 pl-10 pr-4 outline-none focus:ring-2 focus:ring-indigo-500" placeholder="Tên của bạn" /></div>
              </label>
            )}
            <label className="block space-y-1.5 text-xs font-bold text-slate-700">
              <span>Email</span>
              <div className="relative"><Mail className="absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" /><input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required autoComplete="email" className="w-full rounded-xl border border-slate-200 py-3 pl-10 pr-4 outline-none focus:ring-2 focus:ring-indigo-500" placeholder="ban@example.com" /></div>
            </label>
            <label className="block space-y-1.5 text-xs font-bold text-slate-700">
              <span>Mật khẩu</span>
              <div className="relative"><LockKeyhole className="absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" /><input type="password" value={password} onChange={(event) => setPassword(event.target.value)} required minLength={mode === 'register' ? 8 : 1} maxLength={128} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} className="w-full rounded-xl border border-slate-200 py-3 pl-10 pr-4 outline-none focus:ring-2 focus:ring-indigo-500" placeholder={mode === 'register' ? 'Tối thiểu 8 ký tự' : 'Mật khẩu'} /></div>
            </label>
            {error && <p className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs font-semibold text-rose-700">{error}</p>}
            <button disabled={submitting} className="w-full rounded-xl bg-indigo-600 px-5 py-3 text-sm font-extrabold text-white shadow-lg shadow-indigo-500/20 transition hover:bg-indigo-700 disabled:opacity-60">{submitting ? 'Đang xử lý...' : mode === 'login' ? 'Đăng nhập' : 'Đăng ký'}</button>
          </form>
          <p className="mt-6 text-center text-xs text-slate-500">{mode === 'login' ? 'Chưa có tài khoản?' : 'Đã có tài khoản?'}{' '}<Link className="font-extrabold text-indigo-600 hover:text-indigo-700" to={mode === 'login' ? '/register' : '/login'}>{mode === 'login' ? 'Đăng ký ngay' : 'Đăng nhập'}</Link></p>
        </div>
      </div>
    </div>
  );
};
