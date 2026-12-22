import { SiteHeader } from "@/components/layout/site-header";
import { FeaturesSection } from "@/features/landing/features-section";
import { Hero } from "@/features/landing/hero";
import { CoverageMarquee, CtaSection, HowSection, SiteFooter, WhySection, ZonesSection } from "@/features/landing/sections";

export default function LandingPage() {
  return (
    <>
      <SiteHeader />
      <main id="main">
        <Hero />
        <CoverageMarquee />
        <WhySection />
        <FeaturesSection />
        <HowSection />
        <ZonesSection />
        <CtaSection />
      </main>
      <SiteFooter />
    </>
  );
}
