import type { ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';

import { useAuth } from '../context/AuthContext.js';
import type { UserRole } from '../types.js';
import Loader from './Loader';
import Message from './Message';

// Защищённый маршрут: перенаправляет на /login, если пользователь не авторизован.
interface ProtectedRouteProps {
  children: ReactNode;
  requiredRole?: UserRole;
}

function ProtectedRoute({ children, requiredRole }: ProtectedRouteProps) {
  const { isAuthenticated, isLoading, user } = useAuth();
  const location = useLocation();

  if (isLoading) return <Loader text="Проверка сессии..." />;

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (requiredRole && user?.role !== requiredRole && user?.role !== 'admin') {
    return <Message type="error">Недостаточно прав для доступа к этой странице.</Message>;
  }

  return children;
}

export default ProtectedRoute;
