import { useEffect, useRef } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "@/hooks/use-auth";

export function OAuthCallbackPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { loginWithToken } = useAuth();
  
  
  
  const hasAttemptedLogin = useRef(false);

  useEffect(() => {
    if (hasAttemptedLogin.current) return;
    hasAttemptedLogin.current = true;

    const token = searchParams.get("token");
    if (!token) {
      console.error("No token found in OAuth callback URL.");
      navigate("/login", { replace: true });
      return;
    }

    loginWithToken(token)
      .then(() => {
        
        navigate("/dashboard", { replace: true });
      })
      .catch((err) => {
        console.error("OAuth token validation failed:", err);
        navigate("/login", { replace: true });
      });
  }, [searchParams, navigate, loginWithToken]);

  return (
    <div className="flex min-h-screen w-full flex-col items-center justify-center bg-background text-foreground">
      <div className="flex animate-pulse flex-col items-center gap-6">
        <div className="flex h-16 w-16 overflow-hidden items-center justify-center rounded-2xl bg-black shadow-lg shadow-primary/20">
          <img src="/logo.png" alt="CodeAtlas Logo" className="h-full w-full object-cover scale-[2.2] animate-spin" />
        </div>
        <h2 className="text-xl font-medium tracking-tight">Authenticating...</h2>
      </div>
    </div>
  );
}
