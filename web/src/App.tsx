import { Routes, Route, Navigate } from "react-router-dom";
import { AppLayout } from "./components/layout/AppLayout";
import { ProtectedRoute } from "./components/auth/ProtectedRoute";
import { LoginPage } from "./components/auth/LoginPage";
import { DashboardPage } from "./pages/dashboard";
import LeadsPage from "./pages/leads";
import InventoryPage from "./pages/InventoryPage";
import DevelopmentsPage from "./pages/DevelopmentsPage";
import ProposalApprovalPage from "./pages/ProposalApprovalPage";
import DocumentUploadPage from "./pages/DocumentUploadPage";
import PortalPage from "./pages/PortalPage";
import FinancingDocUploadPage from "./pages/FinancingDocUploadPage";
import FinancingDashboardPage from "./pages/FinancingDashboardPage";
import CustomerFinancingPage from "./pages/CustomerFinancingPage";
import LGPDPage from "./pages/LGPDPage";
import DocumentChecklistPage from "./pages/DocumentChecklistPage";
import ContractPage from "./pages/ContractPage";
import InventoryImportPage from "./pages/InventoryImportPage";
import { BillingPage } from "./pages/BillingPage";
import { AIModelPage } from "./pages/AIModelPage";
import { ERPConfigPage } from "./pages/ERPConfigPage";
import { SuperAdminPage } from "./pages/SuperAdminPage";
import AdminPanel from "./pages/admin/AdminPanel";
import AgendaPage from "./pages/AgendaPage";
import ProposalsPage from "./pages/ProposalsPage";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/doc-upload/:token" element={<DocumentUploadPage />} />
      <Route path="/portal/:token" element={<PortalPage />} />
      <Route path="/financiamento/doc-upload/:token" element={<FinancingDocUploadPage />} />

      <Route
        path="/"
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<DashboardPage />} />
        <Route path="leads" element={<LeadsPage />} />
        <Route path="inventory" element={<DevelopmentsPage />} />
        <Route path="inventory/import" element={<InventoryImportPage />} />
        <Route path="inventory/:developmentId" element={<InventoryPage />} />
        <Route path="proposals/approval" element={<ProposalApprovalPage />} />
        <Route path="propostas" element={<ProposalsPage />} />
        <Route path="agenda" element={<AgendaPage />} />
        <Route path="proposals/:proposalId/documents" element={<DocumentChecklistPage />} />
        <Route path="proposals/:proposalId/contract" element={<ContractPage />} />
        <Route
          path="pos-venda/financiamento"
          element={
            <ProtectedRoute requiredPermission="analytics:read">
              <FinancingDashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="pos-venda/clientes/:customerId"
          element={
            <ProtectedRoute requiredPermission="customers:read">
              <CustomerFinancingPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="settings/billing"
          element={
            <ProtectedRoute requiredPermission="billing:read">
              <BillingPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="settings/erp"
          element={
            <ProtectedRoute requiredPermission="billing:manage">
              <ERPConfigPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="settings/lgpd"
          element={
            <ProtectedRoute requiredPermission="billing:manage">
              <LGPDPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="settings/ai-model"
          element={
            <ProtectedRoute requiredPermission="leads:read">
              <AIModelPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="super-admin"
          element={
            <ProtectedRoute requiredRole="super_admin">
              <SuperAdminPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="admin"
          element={
            <ProtectedRoute requiredRoles={["admin", "super_admin"]}>
              <AdminPanel />
            </ProtectedRoute>
          }
        />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Route>
    </Routes>
  );
}
