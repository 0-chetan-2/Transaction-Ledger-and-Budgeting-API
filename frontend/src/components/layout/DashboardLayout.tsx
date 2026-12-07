
import { Suspense, useEffect, useState } from "react";
import {
    Wallet,
    LayoutDashboard,
    ArrowLeftRight,
    Settings,
    Search,
    Bell,
    ChevronDown,
    Menu,
    X,
    LogOut,
    ChartColumn,
} from "lucide-react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import { checkHealth } from "../../api/health";
import { useAuth } from "../../context/AuthContext";

function DashboardLayout() {
    const [backendStatus, setBackendStatus] = useState("checking");
    const [sidebarOpen, setSidebarOpen] = useState(false);

    const { user, logout } = useAuth();
    const navigate = useNavigate();
    const location = useLocation();

    const pageNames: Record<string, string> = {
        "/": "Overview",
        "/transactions": "Transactions",
        "/budgets": "Budgets",
        "/analytics": "Analytics",
    };

    const pageName = pageNames[location.pathname] || "Overview";

    useEffect(() => {
        checkHealth()
            .then(() => setBackendStatus("connected"))
            .catch(() => setBackendStatus("disconnected"));
    }, []);

    const handleLogout = () => {
        logout();
        navigate("/login", { replace: true });
    };

    const closeSidebar = () => setSidebarOpen(false);

    return (
        <div className="app-shell">
            {sidebarOpen && (
                <div className="mobile-overlay" onClick={closeSidebar} />
            )}

            <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
                <div className="brand">
                    <div className="brand-mark">
                        <Wallet size={19} strokeWidth={2} />
                    </div>

                    <span>
                        ledger<span className="brand-period">.</span>
                    </span>

                    <button
                        className="mobile-close"
                        onClick={closeSidebar}
                        aria-label="Close sidebar"
                    >
                        <X size={19} />
                    </button>
                </div>

                <div className="workspace">
                    <div className="workspace-avatar">P</div>

                    <div className="workspace-info">
                        <span className="workspace-name">Personal workspace</span>
                        <span className="workspace-plan">Finance account</span>
                    </div>

                    <ChevronDown size={15} className="muted-icon" />
                </div>

                <div className="nav-section">
                    <span className="nav-heading">WORKSPACE</span>

                    <nav>
                        <NavLink
                            to="/"
                            end
                            onClick={closeSidebar}
                            className={({ isActive }) =>
                                `nav-item ${isActive ? "active" : ""}`
                            }
                        >
                            <LayoutDashboard size={18} strokeWidth={1.8} />
                            <span>Overview</span>
                        </NavLink>

                        <NavLink
                            to="/transactions"
                            onClick={closeSidebar}
                            className={({ isActive }) =>
                                `nav-item ${isActive ? "active" : ""}`
                            }
                        >
                            <ArrowLeftRight size={18} strokeWidth={1.8} />
                            <span>Transactions</span>
                        </NavLink>

                        <NavLink
                            to="/budgets"
                            onClick={closeSidebar}
                            className={({ isActive }) =>
                                `nav-item ${isActive ? "active" : ""}`
                            }
                        >
                            <Wallet size={18} strokeWidth={1.8} />
                            <span>Budgets</span>
                        </NavLink>

                        <NavLink
                            to="/analytics"
                            onClick={closeSidebar}
                            className={({ isActive }) =>
                                `nav-item ${isActive ? "active" : ""}`
                            }
                        >
                            <ChartColumn size={18} strokeWidth={1.8} />
                            <span>Analytics</span>
                        </NavLink>
                    </nav>
                </div>

                <div className="sidebar-bottom">
                    <div className="backend-indicator">
                        <span className={`status-dot ${backendStatus}`} />
                        <span>
                            {backendStatus === "connected"
                                ? "API connected"
                                : backendStatus === "checking"
                                    ? "Checking API"
                                    : "API disconnected"}
                        </span>
                    </div>

                    <button className="nav-item" disabled>
                        <Settings size={18} strokeWidth={1.8} />
                        <span>Settings</span>
                    </button>

                    <div className="profile">
                        <div className="profile-avatar">
                            {user?.username?.slice(0, 2).toUpperCase() || "U"}
                        </div>

                        <div className="profile-info">
                            <span className="profile-name">
                                {user?.username || "User"}
                            </span>
                            <span className="profile-email">
                                {user?.email || ""}
                            </span>
                        </div>

                        <button
                            className="profile-logout"
                            onClick={handleLogout}
                            title="Sign out"
                            aria-label="Sign out"
                        >
                            <LogOut size={17} />
                        </button>
                    </div>
                </div>
            </aside>

            <main className="main-area">
                <header className="topbar">
                    <div className="topbar-left">
                        <button
                            className="mobile-menu"
                            onClick={() => setSidebarOpen(true)}
                            aria-label="Open sidebar"
                        >
                            <Menu size={20} />
                        </button>

                        <span className="breadcrumb">Workspace</span>
                        <span className="breadcrumb-divider">/</span>
                        <span className="breadcrumb-current">{pageName}</span>
                    </div>

                    <div className="topbar-actions">
                        <button className="icon-button" aria-label="Search">
                            <Search size={18} />
                        </button>

                        <button className="icon-button" aria-label="Notifications">
                            <Bell size={18} />
                        </button>

                        <div className="topbar-divider" />

                        <div className="topbar-date">
                            {new Date().toLocaleDateString("en-IN", {
                                month: "long",
                                year: "numeric",
                            })}
                        </div>
                    </div>
                </header>

                <div className="page-content">
                    <Suspense
                        fallback={
                            <div className="page-loading">
                                Loading page...
                            </div>
                        }
                    >
                        <Outlet />
                    </Suspense>
                </div>
            </main>
        </div>
    );
}

export default DashboardLayout;
