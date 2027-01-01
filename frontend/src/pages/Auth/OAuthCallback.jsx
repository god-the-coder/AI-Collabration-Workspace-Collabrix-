import { useEffect, useRef, useState } from "react";
import { NavLink, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { oauthCallback } from "../../services/auth/authService";
import useAuthStore from "../../store/authStore";
import { extractApiError } from "../../utils/apiError";
import { OAUTH_DESTINATION_KEY } from "./OAuthButtons";

export default function OAuthCallback() {
  const { provider } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const fetchCurrentUser = useAuthStore((state) => state.fetchCurrentUser);
  const startedRef = useRef(false);
  const providerError = searchParams.get("error");
  const errorDescription = searchParams.get("error_description");
  const code = searchParams.get("code");
  const state = searchParams.get("state");

  const paramError = providerError
    ? errorDescription || `Authentication cancelled (${providerError}).`
    : !code || !state
    ? "Missing OAuth authorization code or state."
    : "";

  const [asyncError, setAsyncError] = useState("");
  const error = paramError || asyncError;

  useEffect(() => {
    if (paramError || startedRef.current) return;
    startedRef.current = true;

    const completeOAuth = async () => {
      try {
        const redirectUri = `${window.location.origin}/oauth/${provider}/callback`;
        await oauthCallback(provider, {
          code,
          state,
          redirect_uri: redirectUri,
        });
        await fetchCurrentUser();

        const savedDestination = sessionStorage.getItem(OAUTH_DESTINATION_KEY);
        sessionStorage.removeItem(OAUTH_DESTINATION_KEY);
        const destination =
          typeof savedDestination === "string" &&
          savedDestination.startsWith("/invitations/") &&
          savedDestination.endsWith("/accept")
            ? savedDestination
            : "/dashboard";

        navigate(destination, { replace: true });
      } catch (err) {
        setAsyncError(extractApiError(err, "OAuth sign-in failed. Please try again."));
      }
    };

    completeOAuth();
  }, [provider, code, state, paramError, navigate, fetchCurrentUser]);

  const providerLabel = provider === "github" ? "GitHub" : "Google";

  return (
    <div className="flex min-h-screen w-full items-center justify-center bg-[#FAFAF9] px-6 text-zinc-900 dark:bg-[#0E0F13] dark:text-zinc-100">
      <div className="w-full max-w-[420px] rounded-3xl border border-zinc-200/80 bg-white/85 p-8 text-center shadow-[0_20px_50px_-15px_rgba(24,24,27,0.12)] backdrop-blur-xl dark:border-white/[0.08] dark:bg-[#161720]/85">
        {error ? (
          <>
            <h1 className="text-[19px] font-semibold text-zinc-900 dark:text-zinc-100">
              {providerLabel} Sign-In Failed
            </h1>
            <p className="mt-2.5 text-[13.5px] text-red-600 dark:text-red-400">
              {error}
            </p>
            <NavLink
              to="/login"
              className="mt-6 inline-flex items-center justify-center rounded-2xl bg-gradient-to-r from-indigo-600 to-violet-600 px-5 py-2.5 text-[13.5px] font-medium text-white transition-all hover:opacity-95"
            >
              Back to Sign in
            </NavLink>
          </>
        ) : (
          <>
            <div className="mx-auto mb-4 h-9 w-9 animate-spin rounded-full border-2 border-indigo-500/30 border-t-indigo-600 dark:border-indigo-400/30 dark:border-t-indigo-400" />
            <h1 className="text-[18px] font-semibold text-zinc-900 dark:text-zinc-100">
              Signing in with {providerLabel}...
            </h1>
            <p className="mt-1.5 text-[13px] text-zinc-500 dark:text-zinc-400">
              Completing your authentication, please wait.
            </p>
          </>
        )}
      </div>
    </div>
  );
}
