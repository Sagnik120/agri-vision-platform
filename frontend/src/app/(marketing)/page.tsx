import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { Landing } from "@/features/landing/landing";

export default function LandingPage() {
  return (
    <>
      <SiteHeader />
      <Landing />
      <SiteFooter />
    </>
  );
}
