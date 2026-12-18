import { useState, type FormEvent } from 'react';
import { api } from './api';
import { Logo } from './Logo';

export function Login({ onSignedIn }: { onSignedIn: () => void }) {
  const [token, setToken] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError('');
    const result = await api.signIn(token.trim()).catch(() => ({ ok: false }));
    setBusy(false);
    if (result.ok) onSignedIn();
    else setError("That token doesn't match ADMIN_TOKEN on the server.");
  };

  return (
    <div className="login">
      <form className="panel" onSubmit={(e) => void submit(e)}>
        <div className="brand" style={{ background: '#17202A', color: '#fff', borderRadius: 8, padding: '10px 12px' }}>
          <Logo />
          <span>Open Raccoon</span>
        </div>
        <label className="f">
          <span>Admin token</span>
          <input type="password" autoComplete="current-password" autoFocus value={token} onChange={(e) => setToken(e.target.value)} />
        </label>
        {error && <p className="alert" role="alert">{error}</p>}
        <button className="b p" disabled={busy || !token.trim()}>{busy ? 'Signing in…' : 'Sign in'}</button>
      </form>
    </div>
  );
}
