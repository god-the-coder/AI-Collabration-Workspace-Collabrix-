import { useState } from "react";
import { getOAuthUrl } from "../../services/auth/authService";
import { extractApiError } from "../../utils/apiError";

export const OAUTH_DESTINATION_KEY = "collabrix_oauth_destination";

export default function OAuthButtons({ onError, invitationPath, disabled = false }) {
  const [loadingProvider, setLoadingProvider] = useState(null);

  const handleOAuth = async (provider) => {
    if (disabled || loadingProvider) return;
    try {
      onError?.("");
      setLoadingProvider(provider);

      if (
        typeof invitationPath === "string" &&
        invitationPath.startsWith("/invitations/") &&
        invitationPath.endsWith("/accept")
      ) {
        sessionStorage.setItem(OAUTH_DESTINATION_KEY, invitationPath);
      } else {
        sessionStorage.removeItem(OAUTH_DESTINATION_KEY);
      }

      const redirectUri = `${window.location.origin}/oauth/${provider}/callback`;
      const data = await getOAuthUrl(provider, redirectUri);
      window.location.assign(data.authorization_url);
    } catch (err) {
      setLoadingProvider(null);
      onError?.(
        extractApiError(
          err,
          `Could not start ${provider === "google" ? "Google" : "GitHub"} sign-in.`
        )
      );
    }
  };

  return (
    <div className="mt-4 grid grid-cols-2 gap-3">
      <OAuthButton
        icon={<GoogleIcon />}
        label={loadingProvider === "google" ? "Connecting..." : "Google"}
        disabled={disabled || Boolean(loadingProvider)}
        onClick={() => handleOAuth("google")}
      />
      <OAuthButton
        icon={<GithubIcon />}
        label={loadingProvider === "github" ? "Connecting..." : "GitHub"}
        disabled={disabled || Boolean(loadingProvider)}
        onClick={() => handleOAuth("github")}
      />
    </div>
  );
}

function OAuthButton({ icon, label, disabled, onClick }) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onClick}
      className="flex items-center justify-center gap-2 rounded-2xl border border-zinc-200 bg-zinc-100/60 py-2.5 text-[13.5px] font-medium text-zinc-700 transition-all duration-200 hover:-translate-y-px hover:border-zinc-300 hover:bg-zinc-100 hover:shadow-[0_6px_16px_-8px_rgba(24,24,27,0.16)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400/30 active:translate-y-0 active:scale-[0.985] disabled:cursor-not-allowed disabled:opacity-60 dark:border-white/[0.07] dark:bg-[#14151D]/60 dark:text-zinc-300 dark:hover:border-white/[0.14] dark:hover:bg-[#14151D]/90 dark:hover:shadow-[0_10px_24px_-10px_rgba(0,0,0,0.55)] dark:focus-visible:ring-indigo-400/25"
    >
      <span className="text-zinc-500 dark:text-zinc-400">{icon}</span>
      {label}
    </button>
  );
}

function GoogleIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 48 48">
      <path fill="#FFC107" d="M43.611,20.083H42V20H24v8h11.303c-1.649,4.657-6.08,8-11.303,8c-6.627,0-12-5.373-12-12 c0-6.627,5.373-12,12-12c3.059,0,5.842,1.154,7.961,3.039l5.657-5.657C34.046,6.053,29.268,4,24,4C12.955,4,4,12.955,4,24 c0,11.045,8.955,20,20,20c11.045,0,20-8.955,20-20C44,22.659,43.862,21.35,43.611,20.083z" />
      <path fill="#FF3D00" d="M6.306,14.691l6.571,4.819C14.655,15.108,18.961,12,24,12c3.059,0,5.842,1.154,7.961,3.039 l5.657-5.657C34.046,6.053,29.268,4,24,4C16.318,4,9.656,8.337,6.306,14.691z" />
      <path fill="#4CAF50" d="M24,44c5.166,0,9.86-1.977,13.409-5.192l-6.19-5.238C29.211,35.091,26.715,36,24,36 c-5.202,0-9.619-3.317-11.283-7.946l-6.522,5.025C9.505,39.556,16.227,44,24,44z" />
      <path fill="#1976D2" d="M43.611,20.083H42V20H24v8h11.303c-0.792,2.237-2.231,4.166-4.087,5.571 c0.001-0.001,0.002-0.001,0.003-0.002l6.19,5.238C36.971,39.205,44,34,44,24C44,22.659,43.862,21.35,43.611,20.083z" />
    </svg>
  );
}

function GithubIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
      <path d="M12 2a10 10 0 0 0-3.16 19.49c.5.09.68-.22.68-.48v-1.7c-2.78.6-3.37-1.34-3.37-1.34-.46-1.16-1.11-1.47-1.11-1.47-.91-.62.07-.61.07-.61 1 .07 1.53 1.03 1.53 1.03.89 1.52 2.34 1.08 2.91.83.09-.65.35-1.08.63-1.33-2.22-.25-4.56-1.11-4.56-4.94 0-1.09.39-1.98 1.03-2.68-.1-.25-.45-1.27.1-2.65 0 0 .84-.27 2.75 1.02a9.6 9.6 0 0 1 5 0c1.91-1.29 2.75-1.02 2.75-1.02.55 1.38.2 2.4.1 2.65.64.7 1.03 1.59 1.03 2.68 0 3.84-2.35 4.68-4.58 4.93.36.31.68.92.68 1.85v2.74c0 .26.18.58.69.48A10 10 0 0 0 12 2Z" />
    </svg>
  );
}
