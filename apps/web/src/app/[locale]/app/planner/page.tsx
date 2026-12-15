import { Suspense } from "react";
import { PlannerPage } from "@/components/app/PlannerPage";

export const metadata = { title: "Planner" };

export default function Page() {
  return (
    <Suspense>
      <PlannerPage />
    </Suspense>
  );
}
