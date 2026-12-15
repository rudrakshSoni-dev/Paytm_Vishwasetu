import { Suspense } from "react";
import { PaymentsPage } from "@/components/app/PaymentsPage";

export const metadata = { title: "Payments" };

export default function Page() {
  return (
    <Suspense>
      <PaymentsPage />
    </Suspense>
  );
}
