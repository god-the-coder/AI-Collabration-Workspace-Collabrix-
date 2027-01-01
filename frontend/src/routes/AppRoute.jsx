import { Suspense, lazy } from "react";
import { Routes, Route } from "react-router-dom";
import ProtectedRoute from "./ProtectedRoute";
import DashboardLayout from "../components/layout/DashboardLayout";
import WorkspaceLayout from "../components/layout/WorkSpaceLayout";
import ProjectLayout from "../components/layout/ProjectLayout";
import { Skeleton } from "../components/ui/Skeleton";

const Landing = lazy(() => import("../pages/Landing/Landing"));
const Login = lazy(() => import("../pages/Auth/Login"));
const Register = lazy(() => import("../pages/Auth/Register"));
const ForgotPassword = lazy(() => import("../pages/Auth/ForgotPassword"));
const ResetPassword = lazy(() => import("../pages/Auth/ResetPassword"));
const OAuthCallback = lazy(() => import("../pages/Auth/OAuthCallback"));
const Dashboard = lazy(() => import("../pages/Dashboard/Dashboard"));
const WorkspaceOverview = lazy(() => import("../pages/Workspaces/WorkspaceOverview"));
const Workspaces = lazy(() => import("../pages/Workspaces/Workspaces"));
const WorkspaceProjects = lazy(() => import("../pages/Workspaces/WorkspaceProjects"));
const WorkspaceMembers = lazy(() => import("../pages/Workspaces/WorkspaceMembers"));
const WorkspaceSettings = lazy(() => import("../pages/Workspaces/WorkspaceSettings"));
const WorkspaceFiles = lazy(() => import("../pages/Workspaces/WorkspaceFiles"));
const Projects = lazy(() => import("../pages/Projects/Projects"));
const Overview = lazy(() => import("../pages/Projects/Overview"));
const ProjectTasks = lazy(() => import("../pages/Projects/ProjectTasks"));
const ProjectMembers = lazy(() => import("../pages/Projects/ProjectMembers"));
const Tasks = lazy(() => import("../pages/Tasks/Tasks"));
const AIAssistant = lazy(() => import("../pages/AIAssistant/AiAssistant"));
const Profile = lazy(() => import("../pages/Profile/Profile"));
const Settings = lazy(() => import("../pages/Settings/Settings"));
const Chats = lazy(() => import("../pages/chats/Chats"));
const Notifications = lazy(() => import("../pages/Notifications/Notifications"));
const AcceptInvitation = lazy(() => import("../pages/Invitations/AcceptInvitation"));
const Test = lazy(() => import("../pages/Test"));

function RouteFallback() {
  return (
    <div className="mx-auto max-w-[1200px] space-y-4 px-6 py-8 lg:px-8">
      <Skeleton className="h-7 w-48" />
      <Skeleton className="h-28 w-full rounded-2xl" />
      <div className="grid gap-4 sm:grid-cols-2">
        <Skeleton className="h-40 rounded-2xl" />
        <Skeleton className="h-40 rounded-2xl" />
      </div>
    </div>
  );
}

function AppRoutes() {
  return (
    <Suspense fallback={<RouteFallback />}>
      <Routes>
        <Route path="/test" element={<Test />} />

        {/* Landing */}
        <Route path="/" element={<Landing />} />

        {/* Guest Routes */}
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/invitations/:token/accept" element={<AcceptInvitation />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password/:token" element={<ResetPassword />} />
        <Route path="/oauth/:provider/callback" element={<OAuthCallback />} />

        {/* Protected Application */}
        <Route
          element={
            <ProtectedRoute>
              <DashboardLayout />
            </ProtectedRoute>
          }
        >
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/workspaces" element={<Workspaces />} />
          <Route path="/projects" element={<Projects />} />
          <Route path="/tasks" element={<Tasks />} />
          <Route path="/ai-assistant" element={<AIAssistant />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/profile/:userId" element={<Profile />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/notifications" element={<Notifications />} />

          {/* Workspace Module */}
          <Route path="/workspaces/:workspaceId" element={<WorkspaceLayout />}>
            <Route index element={<WorkspaceOverview />} />
            <Route path="projects" element={<WorkspaceProjects />} />
            <Route path="members" element={<WorkspaceMembers />} />
            <Route path="chat" element={<Chats />} />
            <Route path="settings" element={<WorkspaceSettings />} />
            <Route path="files" element={<WorkspaceFiles />} />
          </Route>

          {/* Project Module */}
          <Route path="/projects/:projectId" element={<ProjectLayout />}>
            <Route index element={<Overview />} />
            <Route path="tasks" element={<ProjectTasks />} />
            <Route path="members" element={<ProjectMembers />} />
            <Route path="chats" element={<Chats />} />
          </Route>

          <Route path="/chats" element={<Chats />} />
        </Route>
      </Routes>
    </Suspense>
  );
}

export default AppRoutes;
