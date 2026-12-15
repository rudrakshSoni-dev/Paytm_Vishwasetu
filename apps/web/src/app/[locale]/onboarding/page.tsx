import { setRequestLocale } from "next-intl/server";
import { Suspense } from "react";
import { Onboarding } from "@/components/onboarding/Onboarding";

export const metadata = { title: "Onboarding" };

export default async function Page({ params }: PageProps<"/[locale]/onboarding">) {
  const { locale } = await params;
  setRequestLocale(locale);
  return (
    <Suspense>
      <Onboarding />
    </Suspense>
  );
}
