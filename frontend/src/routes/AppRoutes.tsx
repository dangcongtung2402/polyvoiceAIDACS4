import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { AppLayout } from '../layouts/AppLayout';
import { CreateVideoPage } from '../pages/CreateVideoPage';
import { ProcessingPage } from '../pages/ProcessingPage';
import { VideoPlayerPage } from '../pages/VideoPlayerPage';
import { MyVideosPage } from '../pages/MyVideosPage';
import { AuthPage } from '../pages/AuthPage';
import { ProtectedRoute } from '../auth/ProtectedRoute';

export const AppRoutes: React.FC = () => {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route element={<ProtectedRoute />}>
       <Route element={<AppLayout />}>
        {/* Default route redirects to /create */}
        <Route path="/" element={<Navigate to="/create" replace />} />
        
        {/* Màn 1: Create Multilingual Video */}
        <Route path="/create" element={<CreateVideoPage />} />

        {/* Màn 2: Processing Pipeline */}
        <Route path="/processing/:id" element={<ProcessingPage />} />

        {/* Màn 3: Result Multilingual Video Player */}
        <Route path="/video/:id" element={<VideoPlayerPage />} />

        {/* Màn 4: My Videos History */}
        <Route path="/videos" element={<MyVideosPage />} />

        {/* Catch-all fallback */}
        <Route path="*" element={<Navigate to="/create" replace />} />
       </Route>
      </Route>
    </Routes>
  );
};
