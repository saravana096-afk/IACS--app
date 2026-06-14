import { Layout, Menu, Typography } from "antd";
import { Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth/AuthProvider";
import NotificationBell from "./components/NotificationBell";
import ProtectedRoute from "./components/ProtectedRoute";
import CaseDetail from "./pages/user/CaseDetail";
import CreateCase from "./pages/user/CreateCase";
import MyCases from "./pages/user/MyCases";
import Workbasket from "./pages/user/Workbasket";
import Worklist from "./pages/user/Worklist";
import Entities from "./pages/admin/Entities";
import EntityRelations from "./pages/admin/EntityRelations";
import OrgStructure from "./pages/admin/OrgStructure";
import Users from "./pages/admin/Users";

const { Header, Content, Sider } = Layout;

const ENTITY_ROLES = ["entity_user", "first_approver", "intermediate_approver", "entity_head"];
const ADEO_ROLES = ["department_head", "department_analyst", "section_head", "section_analyst", "sector_head"];

function AppLayout() {
  const { user, logout } = useAuth();
  const loc = useLocation();

  if (!user) return <Navigate to="/login" replace />;

  const isAdmin = user.role === "admin";
  const isEntity = ENTITY_ROLES.includes(user.role);

  const menuItems = [
    ...(!isAdmin ? [
      { key: "/workbasket", label: <Link to="/workbasket">Workbasket</Link> },
      { key: "/worklist", label: <Link to="/worklist">Worklist</Link> },
      { key: "/cases", label: <Link to="/cases">Cases</Link> },
      ...(isEntity ? [{ key: "/cases/new", label: <Link to="/cases/new">New Request</Link> }] : []),
    ] : []),
    ...(isAdmin ? [
      { key: "/admin/users", label: <Link to="/admin/users">Users</Link> },
      { key: "/admin/entities", label: <Link to="/admin/entities">Entities</Link> },
      { key: "/admin/entity-relations", label: <Link to="/admin/entity-relations">Routing</Link> },
      { key: "/admin/org", label: <Link to="/admin/org">Org Structure</Link> },
    ] : []),
  ];

  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Header style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <Typography.Text strong style={{ color: "#fff", fontSize: 18 }}>IACS</Typography.Text>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Typography.Text style={{ color: "#fff" }}>{user.name} · {user.role}</Typography.Text>
          <NotificationBell />
          <Typography.Link onClick={logout} style={{ color: "#ccc" }}>Logout</Typography.Link>
        </div>
      </Header>
      <Layout>
        <Sider width={200} style={{ background: "#fff" }}>
          <Menu mode="inline" selectedKeys={[loc.pathname]} items={menuItems} style={{ height: "100%", borderRight: 0 }} />
        </Sider>
        <Content style={{ padding: 24 }}>
          <Routes>
            <Route path="/" element={<Navigate to={isAdmin ? "/admin/users" : "/workbasket"} />} />
            <Route path="/workbasket" element={<Workbasket />} />
            <Route path="/worklist" element={<Worklist />} />
            <Route path="/cases" element={<MyCases />} />
            <Route path="/cases/new" element={<ProtectedRoute allowedRoles={ENTITY_ROLES}><CreateCase /></ProtectedRoute>} />
            <Route path="/cases/:id" element={<CaseDetail />} />
            <Route path="/admin/users" element={<ProtectedRoute allowedRoles={["admin"]}><Users /></ProtectedRoute>} />
            <Route path="/admin/entities" element={<ProtectedRoute allowedRoles={["admin"]}><Entities /></ProtectedRoute>} />
            <Route path="/admin/entity-relations" element={<ProtectedRoute allowedRoles={["admin"]}><EntityRelations /></ProtectedRoute>} />
            <Route path="/admin/org" element={<ProtectedRoute allowedRoles={["admin"]}><OrgStructure /></ProtectedRoute>} />
          </Routes>
        </Content>
      </Layout>
    </Layout>
  );
}

export default function App() {
  const { ready } = useAuth();
  if (!ready) return <div style={{ padding: 32 }}>Loading...</div>;
  return (
    <Routes>
      <Route path="/*" element={<AppLayout />} />
    </Routes>
  );
}
