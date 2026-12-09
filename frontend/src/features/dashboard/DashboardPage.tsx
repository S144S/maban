import { lazy, Suspense } from "react";
import { ManagementBack } from "@/components/ManagementBack";
import { Management } from "../money-locations/Management";
import { ManagementHub } from "./ManagementHub";
import { ReferenceArtwork } from "../landing/ReferenceArtwork";
import { AccountMenu } from "../auth/AccountMenu";
import type { User } from "../auth/api";
import "./dashboard.css";
import type { Destination } from "@/components/BottomNavigation";

const Shopping = lazy(() => import("../shopping/Shopping").then(module => ({ default: module.Shopping })));
const Reports = lazy(() => import("../reports/Reports").then(module => ({ default: module.Reports })));
const Plants = lazy(() => import("../plants/Plants").then(module => ({ default: module.Plants })));
const Reminders = lazy(() => import("../reminders/Reminders").then(module => ({ default: module.Reminders })));
const HomeContent = lazy(() => import("./HomeContent").then(module => ({ default: module.HomeContent })));
const SkilledPeople = lazy(() => import("../skilled-people/SkilledPeople").then(module => ({ default: module.SkilledPeople })));
type Page = Exclude<Destination, "families">;
export function DashboardPage({ user, page, managedFamilyId, portfolioLoading, onNavigate }: { user: User; page: Page; managedFamilyId: string | null; portfolioLoading: boolean; onNavigate: (page: Destination) => void }) {
  return <div className="dash-shell">
    <a className="skip-link" href="#dashboard-main">رفتن به محتوای اصلی</a>
    <header className="dash-header"><a href="/" aria-label="مابان، صفحهٔ اصلی"><ReferenceArtwork variant="brand" /></a><AccountMenu /></header>
    <main id="dashboard-main" className="dash-main">
      {page === "home" && <Suspense fallback={<p role="status">در حال آماده‌سازی خانه…</p>}><HomeContent userId={user.id} managedFamilyId={managedFamilyId} portfolioLoading={portfolioLoading} onNavigate={onNavigate} /></Suspense>}
      {(page === "reports" || page === "smart-analysis") && <Suspense fallback={<p role="status">در حال آماده‌سازی گزارش…</p>}>
        <Reports key={user.id} userId={user.id} managedFamilyId={managedFamilyId} portfolioLoading={portfolioLoading} analysis={page === "smart-analysis"}
          onOpenAnalysis={() => onNavigate("smart-analysis")} onBack={() => onNavigate("reports")} />
      </Suspense>}
      {page === "budgets" && <ManagementHub onNavigate={onNavigate} />}
      {page === "skilled-people" && managedFamilyId && <Suspense fallback={<p role="status">در حال آماده‌سازی دفترچه…</p>}>
        <SkilledPeople key={managedFamilyId} familyId={managedFamilyId} onBack={() => onNavigate("budgets")} />
      </Suspense>}
      {page === "purchases" && <Suspense fallback={<p role="status">در حال آماده‌سازی لیست خرید…</p>}><Shopping onBack={() => onNavigate("budgets")} onFamilies={() => onNavigate("families")} /></Suspense>}
      {page === "finance" && managedFamilyId && <><div className="dash-welcome management-title-row"><h1 tabIndex={-1}>مالی</h1><ManagementBack onBack={() => onNavigate("budgets")} /></div><Management key={managedFamilyId} familyId={managedFamilyId} userId={user.id} /></>}
      {page === "reminders" && <><div className="dash-welcome management-title-row"><h1 tabIndex={-1}>یادآورها</h1><ManagementBack onBack={() => onNavigate("budgets")} /></div><Suspense fallback={<p role="status">در حال آماده‌سازی یادآورها…</p>}><Reminders key={user.id} /></Suspense></>}
      {page === "plants" && <Suspense fallback={<p role="status">در حال آماده‌سازی گلدون‌ها…</p>}><Plants onFamilies={() => onNavigate("families")} onBack={() => onNavigate("budgets")} /></Suspense>}
    </main>
  </div>;
}
