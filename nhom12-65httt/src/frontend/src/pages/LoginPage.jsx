import { Eye, EyeOff } from 'lucide-react';
import { useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useSession } from '../contexts/SessionContext';
import { loginAccount, registerAccount } from '../services/authService';

export function LoginPage() {
  const [mode, setMode] = useState('login');
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const { setAuthSession, sessionNotice, clearSessionNotice } = useSession();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = location.state?.from || '/';

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    clearSessionNotice?.();
    setLoading(true);
    try {
      const res =
        mode === 'login'
          ? await loginAccount({ email, password })
          : await registerAccount({ email, fullName, password });
      setAuthSession(res.access_token, res.user);
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setError(err?.response?.data?.detail || 'Không thể xác thực tài khoản.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-md rounded-2xl border border-teal-200 bg-white p-6 shadow-xs">
      <h1 className="text-xl font-bold text-[#134E4A]">
        {mode === 'login' ? 'Đăng nhập hệ thống' : 'Đăng ký tài khoản'}
      </h1>
      <p className="mt-1 text-sm text-[#475569]">
        Đồng bộ Wishlist, lịch sử tìm kiếm, gợi ý AI cá nhân hóa và phân quyền Quản trị viên.
      </p>

      {sessionNotice && (
        <p role="status" className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-900">
          {sessionNotice}
        </p>
      )}

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        {mode === 'register' && (
          <div>
            <label className="block text-sm font-medium text-[#134E4A]" htmlFor="fullName">
              Họ và tên
            </label>
            <input
              id="fullName"
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="mt-1 min-h-11 w-full rounded-xl border border-slate-200 px-3 text-sm"
            />
          </div>
        )}

        <div>
          <label className="block text-sm font-medium text-[#134E4A]" htmlFor="email">
            Email
          </label>
          <input
            id="email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1 min-h-11 w-full rounded-xl border border-slate-200 px-3 text-sm"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-[#134E4A]" htmlFor="password">
            Mật khẩu
          </label>
          <div className="relative mt-1">
            <input
              id="password"
              type={showPassword ? 'text' : 'password'}
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="min-h-11 w-full rounded-xl border border-slate-200 px-3 pr-11 text-sm"
            />
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
              className="absolute right-1 top-1/2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100"
            >
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {error && <p className="text-sm font-medium text-[#DC2626]">{error}</p>}

        <button
          type="submit"
          disabled={loading}
          className="min-h-11 w-full rounded-xl bg-[#0F766E] text-sm font-semibold text-white hover:bg-[#0D9488] disabled:opacity-50"
        >
          {loading ? 'Đang xử lý...' : mode === 'login' ? 'Đăng nhập' : 'Tạo tài khoản'}
        </button>
      </form>

      <button
        type="button"
        onClick={() => setMode((m) => (m === 'login' ? 'register' : 'login'))}
        className="mt-4 w-full text-center text-sm font-medium text-[#0369A1] hover:underline"
      >
        {mode === 'login' ? 'Chưa có tài khoản? Đăng ký ngay' : 'Đã có tài khoản? Đăng nhập'}
      </button>
    </div>
  );
}
