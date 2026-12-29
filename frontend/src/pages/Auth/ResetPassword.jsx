import { NavLink, useNavigate, useParams } from "react-router-dom";
import { useState } from "react";
import { resetPassword } from "../../api/auth.api";
import { extractApiError } from "../../utils/apiError";

export default function ResetPassword() {

  const { token } = useParams();
  const navigate = useNavigate();

  const [formData, setFormData] = useState({
    password: "",
    confirm_password: "",
  });
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isDone, setIsDone] = useState(false);

  const handleSubmit = async () => {
    if (!formData.password || !formData.confirm_password) {
      setError("Fill in both password fields.");
      return;
    }

    try {
      setError("");
      setIsLoading(true);

      await resetPassword({
        token,
        password: formData.password,
        confirm_password: formData.confirm_password,
      });

      setIsDone(true);
    }
    catch (err) {
      setError(extractApiError(err, "Could not reset your password. The link may have expired."));
    }
    finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen w-full overflow-hidden bg-[#FAFAF9] text-zinc-900 transition-colors dark:bg-[#0E0F13] dark:text-zinc-100">
      {/* ---------- Ambient background ---------- */}
      <div className="pointer-events-none absolute inset-0">
        <div className="absolute -top-32 -left-24 h-[28rem] w-[28rem] rounded-full bg-indigo-200/30 blur-[120px] dark:bg-indigo-500/[0.08]" />
        <div className="absolute bottom-[-10rem] right-[-6rem] h-[26rem] w-[26rem] rounded-full bg-violet-200/25 blur-[120px] dark:bg-violet-500/[0.07]" />
        <div
          className="absolute inset-0 text-zinc-900/[0.05] dark:text-zinc-100/[0.05]"
          style={{
            backgroundImage: "radial-gradient(currentColor 1px, transparent 1px)",
            backgroundSize: "26px 26px",
            maskImage:
              "radial-gradient(ellipse 80% 70% at 50% 40%, black 40%, transparent 90%)",
            WebkitMaskImage:
              "radial-gradient(ellipse 80% 70% at 50% 40%, black 40%, transparent 90%)",
          }}
        />
      </div>

      <div className="relative mx-auto flex min-h-screen max-w-[1280px] items-center justify-center px-6 py-12">
        <div className="w-full max-w-[368px]">
          <div className="mb-8 flex items-center justify-center gap-2.5">
            <CollabrixMark />
            <span className="text-[17px] font-semibold tracking-tight">
              Collabrix
            </span>
          </div>

          <div className="relative">
            <div className="absolute -inset-px rounded-[18px] bg-gradient-to-b from-zinc-900/[0.04] via-transparent to-transparent dark:from-white/[0.08] dark:via-white/[0.02]" />

            <div className="relative overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 p-7 shadow-[0_8px_30px_-12px_rgba(24,24,27,0.12)] backdrop-blur-xl dark:border-white/[0.08] dark:bg-white/[0.04] dark:shadow-[0_20px_60px_-15px_rgba(0,0,0,0.55)] sm:p-8">
              <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/10 to-transparent dark:via-white/20" />

              {isDone ? (
                <>
                  <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-500 dark:bg-emerald-500/10 dark:text-emerald-400">
                    <CheckIcon />
                  </div>

                  <h1 className="mt-4 text-[20px] font-semibold tracking-tight text-zinc-900 dark:text-zinc-50">
                    Password reset
                  </h1>
                  <p className="mt-1.5 text-[13.5px] leading-relaxed text-zinc-500 dark:text-zinc-400">
                    Your password has been changed. You've been signed out everywhere else for security.
                  </p>

                  <button
                    type="button"
                    onClick={() => navigate("/login", { replace: true })}
                    className="group/btn relative mt-6 w-full overflow-hidden rounded-2xl bg-gradient-to-r from-indigo-600 to-violet-600 px-4 py-3 text-[14px] font-semibold text-white shadow-[0_4px_20px_-4px_rgba(79,70,229,0.4)] transition-all duration-200 hover:-translate-y-px hover:shadow-[0_10px_30px_-6px_rgba(79,70,229,0.55)]"
                  >
                    <span className="relative">Sign In</span>
                  </button>
                </>
              ) : (
                <>
                  <h1 className="text-[24px] font-semibold tracking-tight text-zinc-900 dark:text-zinc-50">
                    Reset your password
                  </h1>
                  <p className="mt-1.5 text-[13.5px] text-zinc-500 dark:text-zinc-400">
                    Choose a new password for your account.
                  </p>

                  <div className="mt-6 space-y-3">
                    {error && (
                      <div className="rounded-xl border border-red-500/20 bg-red-500/10 px-3.5 py-2.5 text-[12.5px] text-red-600 dark:text-red-400">
                        {error}
                      </div>
                    )}

                    <Field
                      label="New Password"
                      type="password"
                      placeholder="••••••••••"
                      icon={<LockIcon />}
                      value={formData.password}
                      onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                    />

                    <Field
                      label="Confirm Password"
                      type="password"
                      placeholder="••••••••••"
                      icon={<LockIcon />}
                      value={formData.confirm_password}
                      onChange={(e) => setFormData({ ...formData, confirm_password: e.target.value })}
                    />

                    <button
                      onClick={handleSubmit}
                      type="button"
                      disabled={isLoading}
                      className="group/btn relative mt-1 w-full overflow-hidden rounded-2xl bg-gradient-to-r from-indigo-600 to-violet-600 px-4 py-3 text-[14px] font-semibold text-white shadow-[0_4px_20px_-4px_rgba(79,70,229,0.4)] transition-all duration-200 hover:-translate-y-px hover:shadow-[0_10px_30px_-6px_rgba(79,70,229,0.55)] active:translate-y-0 active:scale-[0.985] dark:from-indigo-500 dark:to-violet-500"
                    >
                      <span className="absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/12 to-transparent transition-transform duration-700 group-hover/btn:translate-x-full" />
                      <span className="relative">{isLoading ? "Resetting..." : "Reset Password"}</span>
                    </button>
                  </div>

                  <p className="mt-5 text-center text-[13.5px] text-zinc-500 dark:text-zinc-400">
                    <NavLink
                      to="/login"
                      className="font-medium text-zinc-900 transition-colors hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400"
                    >
                      Back to Sign In
                    </NavLink>
                  </p>
                </>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function Field({ label, type, placeholder, icon, value, onChange }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-[13px] font-medium text-zinc-600 dark:text-zinc-300">
        {label}
      </span>
      <span className="group flex items-center gap-2.5 rounded-2xl border border-zinc-200 bg-zinc-100/60 px-3.5 py-2.5 transition-all duration-200 focus-within:border-indigo-400/60 focus-within:bg-white focus-within:shadow-[0_0_0_4px_rgba(99,102,241,0.10)] dark:border-white/[0.07] dark:bg-[#14151D]/60 dark:focus-within:border-indigo-400/50 dark:focus-within:bg-[#14151D]/80">
        <span className="text-zinc-400 transition-colors group-focus-within:text-indigo-500 dark:text-zinc-500 dark:group-focus-within:text-indigo-400">
          {icon}
        </span>
        <input
          type={type}
          placeholder={placeholder}
          onChange={onChange}
          value={value}
          className="w-full bg-transparent text-[14px] text-zinc-900 placeholder:text-zinc-400 focus:outline-none dark:text-zinc-100 dark:placeholder:text-zinc-500/70"
        />
      </span>
    </label>
  );
}

function CollabrixMark() {
  return (
    <svg width="26" height="26" viewBox="0 0 26 26" fill="none">
      <circle cx="10" cy="13" r="7" className="fill-indigo-500/80 dark:fill-indigo-400/80" />
      <circle cx="17" cy="10" r="7" className="fill-violet-400/65 dark:fill-violet-300/65" />
    </svg>
  );
}

function LockIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
      <rect x="4.5" y="11" width="15" height="9.5" rx="2.2" />
      <path d="M8 11V7.5a4 4 0 0 1 8 0V11" strokeLinecap="round" />
    </svg>
  );
}

function CheckIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20 6 9 17l-5-5" />
    </svg>
  );
}
