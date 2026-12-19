import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, ProtectedRoute, RoleRoute, homeRouteForRole, useAuth } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import Login from "./pages/Login";
import AdminDashboard from "./pages/admin/AdminDashboard";
import JudgeMode from "./pages/admin/JudgeMode";
import HodDashboard from "./pages/hod/HodDashboard";
import MentorDashboard from "./pages/mentor/MentorDashboard";
import StudentDashboard from "./pages/student/StudentDashboard";
import StudentDevelopment from "./pages/student/StudentDevelopment";
import StudentWorkflows from "./pages/student/StudentWorkflows";
import { AcademicHubSection } from "./components/AcademicHubSection";
import ZeroMileHub from "./zeromile/ZeroMileHub";

function HomeRedirect() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={homeRouteForRole(user.role)} replace />;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/" element={<HomeRedirect />} />

          <Route
            path="/student"
            element={
              <ProtectedRoute>
                <RoleRoute roles={["STUDENT"]}>
                  
                  <Layout><StudentDashboard /></Layout>
                </RoleRoute>
              </ProtectedRoute>
            }/>
            <Route
            path="/student/zeromile"
            element={
              <ProtectedRoute>
                <RoleRoute roles={["STUDENT"]}>
                  
                  <Layout><StudentDashboard /></Layout>
                </RoleRoute>
              </ProtectedRoute>
            }/>
          <Route
        path="/student/hub"
        element={
          <ProtectedRoute>
            <RoleRoute roles={["STUDENT"]}>
              <Layout>
                <AcademicHubSection />
              </Layout>
            </RoleRoute>
          </ProtectedRoute>
        }
        />
      
          <Route
            path="/student/development"
            element={
              <ProtectedRoute>
                <RoleRoute roles={["STUDENT"]}>
                  <Layout><StudentDevelopment /></Layout>
                </RoleRoute>
              </ProtectedRoute>
            }
          />
          <Route
            path="/student/zero-mile"
            element={
              <ProtectedRoute>
                <RoleRoute roles={["STUDENT"]}>
                  <Layout><ZeroMileHub /></Layout>
                </RoleRoute>
              </ProtectedRoute>
            }
          />
          <Route
            path="/student/workflows"
            element={
              <ProtectedRoute>
                <RoleRoute roles={["STUDENT"]}>
                  <Layout><StudentWorkflows /></Layout>
                </RoleRoute>
              </ProtectedRoute>
            }
          />

          <Route
            path="/mentor"
            element={
              <ProtectedRoute>
                <RoleRoute roles={["MENTOR"]}>
                  <Layout><MentorDashboard /></Layout>
                </RoleRoute>
              </ProtectedRoute>
            }
          />
          <Route
            path="/mentor/schedule"
            element={
              <ProtectedRoute>
                <RoleRoute roles={["MENTOR"]}>
                  <Layout><MentorDashboard showScheduleOnly /></Layout>
                </RoleRoute>
              </ProtectedRoute>
            }
          />

          <Route
            path="/hod"
            element={
              <ProtectedRoute>
                <RoleRoute roles={["HOD"]}>
                  <Layout><HodDashboard /></Layout>
                </RoleRoute>
              </ProtectedRoute>
            }
          />
          <Route
            path="/hod/schedule"
            element={
              <ProtectedRoute>
                <RoleRoute roles={["HOD"]}>
                  <Layout><HodDashboard showScheduleOnly /></Layout>
                </RoleRoute>
              </ProtectedRoute>
            }
          />

          <Route
            path="/admin"
            element={
              <ProtectedRoute>
                <RoleRoute roles={["ADMIN"]}>
                  <Layout><AdminDashboard /></Layout>
                </RoleRoute>
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/judge"
            element={
              <ProtectedRoute>
                <RoleRoute roles={["ADMIN"]}>
                  <Layout><JudgeMode /></Layout>
                </RoleRoute>
              </ProtectedRoute>
            }
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
