import React from 'react';
import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { UserRole } from '../types';
import { LoadingSkeleton } from '../components/UIPrimitives';

export const RoleRoute: React.FC<{ allowedRoles: UserRole[] }> = ({ allowedRoles }) => {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="max-w-4xl mx-auto p-8">
        <LoadingSkeleton count={4} />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (!allowedRoles.includes(user.role)) {
    const redirectPath =
      user.role === 'charging_host'
        ? '/host/dashboard'
        : user.role === 'admin'
        ? '/admin/dashboard'
        : '/user/dashboard';
    return <Navigate to={redirectPath} replace />;
  }
  return <Outlet />;
};
