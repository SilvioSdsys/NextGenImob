import { Navigate, useLocation } from "react-router-dom";
import { useAuthStore } from "../../store/auth";

interface ProtectedRouteProps {
  children: React.ReactNode;
  /** Se definido, exige permissão RBAC (ex.: billing:read). */
  requiredPermission?: string;
  /** Se definido, exige papel no token (ex.: super_admin). */
  requiredRole?: string;
  /** Se definido, exige pelo menos um dos papéis (ex.: admin OU super_admin). */
  requiredRoles?: string[];
}

export function ProtectedRoute({
  children,
  requiredPermission,
  requiredRole,
  requiredRoles,
}: ProtectedRouteProps) {
  const accessToken = useAuthStore((state) => state.accessToken);
  const hasPermission = useAuthStore((state) => state.hasPermission);
  const user = useAuthStore((state) => state.user);
  const location = useLocation();

  if (!accessToken) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (requiredPermission && !hasPermission(requiredPermission)) {
    return <Navigate to="/dashboard" replace />;
  }

  if (requiredRole && !(user?.roles ?? []).includes(requiredRole)) {
    return <Navigate to="/dashboard" replace />;
  }

  if (requiredRoles?.length) {
    const roles = user?.roles ?? [];
    const ok = requiredRoles.some((r) => roles.includes(r));
    if (!ok) {
      return <Navigate to="/dashboard" replace />;
    }
  }

  return <>{children}</>;
}
