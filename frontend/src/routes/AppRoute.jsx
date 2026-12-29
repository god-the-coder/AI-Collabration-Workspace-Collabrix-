


import { BrowserRouter, Routes, Route } from "react-router-dom";
import GuestRoute from "./GuestRoute";
import ProtectedRoute from "./ProtectedRoute";

// Landing
import Landing from "../pages/Landing/Landing";

// auth
import Login from "../pages/Auth/Login";
import Register from "../pages/Auth/Register";
import ForgotPassword from "../pages/Auth/ForgotPassword";
import ResetPassword from "../pages/Auth/ResetPassword";

// dashboard
import Dashboard from "../pages/Dashboard/Dashboard";
import DashboardLayout from "../components/layout/DashboardLayout";

// workspace
import WorkspaceLayout from "../components/layout/WorkSpaceLayout";
import WorkspaceOverview from "../pages/Workspaces/WorkspaceOverview";
import Workspaces from "../pages/Workspaces/Workspaces";
import WorkspaceProjects from "../pages/Workspaces/WorkspaceProjects";
import WorkspaceMembers from "../pages/Workspaces/WorkspaceMembers";
import WorkspaceSettings from "../pages/Workspaces/WorkspaceSettings";
import WorkspaceFiles from "../pages/Workspaces/WorkspaceFiles";

// projects
import Projects from "../pages/Projects/Projects";
import Overview from "../pages/Projects/Overview";
import ProjectLayout from "../components/layout/ProjectLayout";
import ProjectTasks from "../pages/Projects/ProjectTasks";
import ProjectMembers from "../pages/Projects/ProjectMembers";


// tasks
import Tasks from "../pages/Tasks/Tasks";

// ai-assistant
import AIAssistant from "../pages/AIAssistant/AiAssistant";

// profile
import Profile from "../pages/Profile/Profile";

// settings
import Settings from "../pages/Settings/Settings";

// communication module
import Chats from "../pages/chats/Chats";

// notifications
import Notifications from "../pages/Notifications/Notifications";

// invitations
import AcceptInvitation from "../pages/Invitations/AcceptInvitation";

import Test from "../pages/Test";


function AppRoutes() {
    return (
        <Routes>

            <Route path="/test" element={<Test />} />

            {/* Landing */}
            <Route path="/" element={<Landing />} />

            {/* Guest Routes */}
            <Route
                path="/login"
                element={
                    // <GuestRoute>
                    <Login />
                    // </GuestRoute>
                }
            />

            <Route
                path="/register"
                element={
                    // <GuestRoute>
                    <Register />
                    // </GuestRoute>
                }
            />

            <Route
                path="/invitations/:token/accept"
                element={<AcceptInvitation />}
            />

            <Route
                path="/forgot-password"
                element={<ForgotPassword />}
            />

            <Route
                path="/reset-password/:token"
                element={<ResetPassword />}
            />

            {/* Protected Application */}

            <Route
                element={
                    <ProtectedRoute>
                        <DashboardLayout />
                    </ProtectedRoute> 
                }
            >

                {/* Dashboard */}
                <Route path="/dashboard" element={<Dashboard />} />

                {/* Global Modules */}
                <Route path="/workspaces" element={<Workspaces />} />
                <Route path="/projects" element={<Projects />} />
                <Route path="/tasks" element={<Tasks />} />
                <Route path="/ai-assistant" element={<AIAssistant />} />
                <Route path="/profile" element={<Profile />} />
                <Route path="/settings" element={<Settings />} />
                <Route path="/notifications" element={<Notifications />} />

                {/* Workspace Module */}
                <Route
                    path="/workspaces/:workspaceId"
                    element={<WorkspaceLayout />}
                >
                    <Route index element={<WorkspaceOverview />} />

                    <Route
                        path="projects"
                        element={<WorkspaceProjects />}
                    />

                    <Route
                        path="members"
                        element={<WorkspaceMembers />}
                    />

                    <Route
                        path="chat"
                        element={<Chats />}
                    />

                    <Route
                        path="settings"
                        element={<WorkspaceSettings />}
                    />

                    <Route
                        path="files"
                        element={<WorkspaceFiles />}
                    />
                </Route>



                <Route
                    path="/projects/:projectId"
                    element={<ProjectLayout />}
                >
                    <Route index element={<Overview />} />

                    <Route path="tasks" element={<ProjectTasks />} />

                    <Route path="members" element={<ProjectMembers />} />

                    <Route path="chats" element={<Chats />} />

                </Route>

                <Route path="/chats" element={<Chats />} />

            </Route>







        </Routes>
    );
}

export default AppRoutes;