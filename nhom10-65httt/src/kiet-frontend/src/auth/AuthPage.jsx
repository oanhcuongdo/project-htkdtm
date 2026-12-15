import React, { useState } from 'react';
import { Building2, LockKeyhole, Mail } from 'lucide-react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { useAuth } from './AuthContext';
import { isSupabaseConfigured } from '../services/supabase';

export default function AuthPage({ mode }) {
  const { user, loading, signIn, signUp } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const navigate = useNavigate();
  const isRegister = mode === 'register';

  if (loading) return <div className="auth-loading">Đang kiểm tra phiên đăng nhập...</div>;
  if (user) return <Navigate to="/" replace />;

  async function handleSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    setMessage('');

    try {
      if (isRegister) {
        const { data, error: signUpError } = await signUp(email.trim(), password);
        if (signUpError) throw signUpError;
        if (data.session) {
          navigate('/', { replace: true });
        } else {
          setMessage('Đăng ký thành công. Hãy kiểm tra email để xác nhận tài khoản trước khi đăng nhập.');
        }
      } else {
        const { error: signInError } = await signIn(email.trim(), password);
        if (signInError) throw signInError;
        navigate('/', { replace: true });
      }
    } catch (authError) {
      setError(authError.message || 'Không thể xác thực tài khoản.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <Link className="auth-brand" to="/">
          <span className="brand-mark"><Building2 size={20} /></span>
          <span><b>HOTEL<span>BI</span></b><small>INTELLIGENCE SUITE</small></span>
        </Link>
        <div className="auth-heading">
          <h1>{isRegister ? 'Tạo tài khoản' : 'Đăng nhập'}</h1>
          <p>{isRegister ? 'Đăng ký tài khoản người dùng để xem dữ liệu khách sạn.' : 'Đăng nhập để truy cập Hotel BI.'}</p>
        </div>
        {!isSupabaseConfigured && <div className="auth-error">Chưa cấu hình VITE_SUPABASE_URL và publishable/anon key.</div>}
        {error && <div className="auth-error" role="alert">{error}</div>}
        {message && <div className="auth-message" role="status">{message}</div>}
        <form className="auth-form" onSubmit={handleSubmit}>
          <label>
            <span>Email</span>
            <div className="auth-input"><Mail size={16} /><input type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} /></div>
          </label>
          <label>
            <span>Mật khẩu</span>
            <div className="auth-input"><LockKeyhole size={16} /><input type="password" autoComplete={isRegister ? 'new-password' : 'current-password'} minLength={8} required value={password} onChange={(event) => setPassword(event.target.value)} /></div>
            {isRegister && <small>Mật khẩu tối thiểu 8 ký tự.</small>}
          </label>
          <button className="button button-primary auth-submit" type="submit" disabled={busy || !isSupabaseConfigured}>
            {busy ? 'Đang xử lý...' : isRegister ? 'Đăng ký' : 'Đăng nhập'}
          </button>
        </form>
        <p className="auth-switch">
          {isRegister ? 'Đã có tài khoản?' : 'Chưa có tài khoản?'}{' '}
          <Link to={isRegister ? '/login' : '/register'}>{isRegister ? 'Đăng nhập' : 'Đăng ký'}</Link>
        </p>
        <Link className="auth-public-link" to="/">Tiếp tục xem dashboard công khai</Link>
      </section>
    </main>
  );
}
