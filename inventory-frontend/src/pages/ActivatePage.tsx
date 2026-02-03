import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { userService } from '../shared/services/userService'; 


const ActivatePage = () => {
  const { uid, token } = useParams<{ uid: string; token: string }>();
  const navigate = useNavigate();
  const [status, setStatus] = useState<'idle' | 'loading' | 'success' | 'error'>('idle');
  const [message, setMessage] = useState<string>('');
  const [resendEmail, setResendEmail] = useState('');
  const [resendStatus, setResendStatus] = useState<'idle' | 'loading' | 'success' | 'error'>('idle');
  const [resendMessage, setResendMessage] = useState('');

  useEffect(() => {
    if (!uid || !token) {
      setStatus('error');
      setMessage('El enlace de activacion esta incompleto.');
      return;
    }

    const activate = async () => {
      setStatus('loading');
      try {
        await userService.activateAccount({ uid, token });
        setStatus('success');
        setMessage('Tu cuenta fue activada. Te redirigimos al login...');
        setTimeout(() => navigate('/auth/login'), 1400);
      } catch (error: any) {
        setStatus('error');
        setMessage(
          error?.message ||
            'No pudimos activar la cuenta. El token expiro o es invalido. Puedes solicitar un nuevo correo.'
        );
      }
    };

    activate();
  }, [uid, token, navigate]);

  return (
    <div className="min-h-screen bg-gray-100 flex items-center justify-center px-4">
      <div className="max-w-md w-full rounded-3xl bg-white p-8 shadow-lg text-center">
        <p className="text-xs uppercase tracking-widest text-indigo-600">Activacion</p>
        <h1 className="mt-4 text-2xl font-semibold text-gray-900">
          {status === 'loading' && 'Activando tu cuenta...'}
          {status === 'success' && 'Listo!'}
          {status === 'error' && 'Algo salio mal'}
          {status === 'idle' && 'Procesando'}
        </h1>
        <p className="mt-3 text-sm text-gray-500">{message}</p>
        {status === 'error' && (
          <div className="mt-6 space-y-3">
            <input
              type="email"
              value={resendEmail}
              onChange={(e) => setResendEmail(e.target.value)}
              placeholder="Tu correo"
              className="w-full rounded-full border border-gray-200 px-4 py-2 text-sm focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-100"
            />
            <button
              onClick={async () => {
                if (!resendEmail.trim()) {
                  setResendStatus('error');
                  setResendMessage('Ingresa un correo valido.');
                  return;
                }
                setResendStatus('loading');
                setResendMessage('');
                try {
                  await userService.resendActivation(resendEmail.trim());
                  setResendStatus('success');
                  setResendMessage('Correo de activacion enviado. Revisa tu bandeja.');
                } catch (err: any) {
                  setResendStatus('error');
                  setResendMessage(err?.message || 'No se pudo reenviar el correo.');
                }
              }}
              className="inline-flex w-full items-center justify-center rounded-full bg-indigo-600 px-6 py-2 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-60"
              disabled={resendStatus === 'loading'}
            >
              {resendStatus === 'loading' ? 'Enviando...' : 'Reenviar correo'}
            </button>
            {resendMessage && (
              <p
                className={`text-sm ${
                  resendStatus === 'success' ? 'text-emerald-600' : 'text-rose-600'
                }`}
              >
                {resendMessage}
              </p>
            )}
            <button
              onClick={() => navigate('/auth/login')}
              className="text-sm text-gray-500 underline"
            >
              Volver al login
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default ActivatePage;
