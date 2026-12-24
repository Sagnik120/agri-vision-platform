"use client";

import { Phone } from "lucide-react";
import Link from "next/link";

import { Logo } from "@/components/brand/logo";
import { useI18n } from "@/providers/language-provider";

const COPY = {
  en: {
    tagline: "An offline-first, bilingual farm assistant for India's smallholder farmers — crops and livestock, from sowing to selling.",
    product: "Product", resources: "Company", help: "Free helplines",
    links: [["/#features", "Features"], ["/#saathi", "Kisan Saathi"], ["/#evidence", "Evidence"], ["/login?demo=1", "Try the demo"]],
    company: [["/about", "About"], ["/privacy", "Privacy"], ["/terms", "Terms of use"], ["/admin/login", "Admin portal"]],
    lines: [["Kisan Call Centre", "1800-180-1551"], ["Animal health (many states)", "1962"], ["Tele-MANAS (mental health)", "14416"], ["Emergency", "112"]],
    disclaimer: "Agri-Vision gives guidance, not a guarantee. For serious crop or animal disease, notifiable diseases (FMD, lumpy skin, bird flu) and any medicine or pesticide dose, consult your Krishi Vigyan Kendra or a veterinary officer and follow the product label.",
    data: "Data: Open-Meteo (weather) · data.gov.in Agmarknet (mandi prices) · ICAR / DAHD / scheme portals (guides). Prices and schemes change — verify before acting.",
    rights: "All rights reserved.", made: "Built for farmers in India",
  },
  hi: {
    tagline: "भारत के छोटे किसानों के लिए बिना इंटरनेट भी चलने वाला, हिंदी-अंग्रेज़ी खेती सहायक — फसल और पशु, बुवाई से बिक्री तक।",
    product: "सेवाएं", resources: "संस्था", help: "मुफ़्त हेल्पलाइन",
    links: [["/#features", "सुविधाएं"], ["/#saathi", "किसान साथी"], ["/#evidence", "प्रमाण"], ["/login?demo=1", "डेमो देखें"]],
    company: [["/about", "हमारे बारे में"], ["/privacy", "गोपनीयता"], ["/terms", "उपयोग की शर्तें"], ["/admin/login", "एडमिन पोर्टल"]],
    lines: [["किसान कॉल सेंटर", "1800-180-1551"], ["पशु स्वास्थ्य (कई राज्य)", "1962"], ["टेली-मानस (मानसिक स्वास्थ्य)", "14416"], ["आपातकाल", "112"]],
    disclaimer: "Agri-Vision सलाह देता है, गारंटी नहीं। गंभीर फसल/पशु रोग, सूचना-योग्य रोग (खुरपका-मुंहपका, लम्पी स्किन, बर्ड फ्लू) और किसी भी दवा या कीटनाशक की मात्रा के लिए कृषि विज्ञान केंद्र या पशु-चिकित्सक से सलाह लें और लेबल का पालन करें।",
    data: "डेटा: Open-Meteo (मौसम) · data.gov.in एगमार्कनेट (मंडी भाव) · ICAR / DAHD / योजना पोर्टल (जानकारी)। भाव और योजनाएं बदलती रहती हैं — काम से पहले जाँच लें।",
    rights: "सर्वाधिकार सुरक्षित।", made: "भारत के किसानों के लिए",
  },
};

export function SiteFooter() {
  const { lang } = useI18n();
  const c = COPY[lang];
  return (
    <footer className="mt-auto bg-forest-900 text-[#dfe7e1]">
      <div className="mx-auto grid max-w-6xl gap-10 px-6 py-14 sm:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1fr_1.3fr]">
        <div>
          <span className="inline-flex rounded-xl bg-paper px-3 py-2"><Logo /></span>
          <p className="mt-4 max-w-xs text-sm leading-relaxed text-[#b9c7bd]">{c.tagline}</p>
        </div>
        <FooterCol title={c.product} items={c.links} />
        <FooterCol title={c.resources} items={c.company} />
        <div>
          <h3 className="font-sans text-xs font-bold tracking-wider text-[#8fa597] uppercase">{c.help}</h3>
          <ul className="mt-4 space-y-2.5 text-sm">
            {c.lines.map(([name, phone]) => (
              <li key={phone} className="flex items-center justify-between gap-3">
                <span className="text-[#b9c7bd]">{name}</span>
                <a href={`tel:${phone.replace(/-/g, "")}`} className="inline-flex items-center gap-1.5 font-semibold text-white hover:text-ochre-100">
                  <Phone className="size-3.5" /> {phone}
                </a>
              </li>
            ))}
          </ul>
        </div>
      </div>
      <div className="border-t border-white/10">
        <div className="mx-auto max-w-6xl space-y-3 px-6 py-6 text-xs leading-relaxed text-[#8fa597]">
          <p>{c.disclaimer}</p>
          <p>{c.data}</p>
          <p className="flex flex-wrap justify-between gap-2 pt-2 text-[#b9c7bd]">
            <span>© {new Date().getFullYear()} Agri-Vision. {c.rights}</span>
            <span>{c.made} 🇮🇳</span>
          </p>
        </div>
      </div>
    </footer>
  );
}

function FooterCol({ title, items }: { title: string; items: string[][] }) {
  return (
    <div>
      <h3 className="font-sans text-xs font-bold tracking-wider text-[#8fa597] uppercase">{title}</h3>
      <ul className="mt-4 space-y-2.5 text-sm">
        {items.map(([href, label]) => (
          <li key={href}><Link href={href} className="text-[#dfe7e1] hover:text-white hover:underline">{label}</Link></li>
        ))}
      </ul>
    </div>
  );
}
