"use client";

import {
  ArrowRight, BadgeIndianRupee, Beef, BookCheck, Camera, CheckCircle2, CloudOff, CloudSun, HandCoins, Landmark, Languages,
  Mic, ScanLine, ShieldCheck, Sprout, Tractor, WifiOff,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";

import { BlightLeaf, FieldContours, Seedling } from "@/components/brand/illustrations";

import { Reveal } from "@/components/motion/reveal";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";

const C = {
  en: {
    eyebrow: "For India's smallholder farmers · Hindi & English",
    title: "A trusted farm advisor in every farmer's pocket.",
    sub: "Check a sick leaf or animal from one photo, even without internet. Ask Kisan Saathi anything — what to grow, today's weather, government schemes or which mandi pays most — by typing or speaking.",
    demo: "Try the live demo", signup: "Create free account", noLogin: "No sign-up needed for the demo",
    trust: ["Works offline", "Hindi & English, voice or text", "Free for farmers", "Says “I don't know” instead of guessing"],
    statsTitle: "Measured, not claimed",
    stats: [["94.5%", "crop disease accuracy (fine-tuned experts)"], ["1.3 ms", "edge model inference on a laptop CPU (13× faster)"],
            ["100%", "harmful requests stopped in safety tests"], ["+₹101/qtl", "median extra vs the nearest mandi"]],
    cycleEyebrow: "One app for the whole season", cycleTitle: "From choosing a crop to getting the best price",
    cycle: [
      { icon: Tractor, t: "Plan", d: "Best crops for your state, season, water and land — with expected income and risks.", q: "“Which crop should I grow this rabi?”" },
      { icon: Landmark, t: "Schemes", d: "PM-KISAN, crop insurance, KCC loans, solar pumps — which ones you qualify for and the papers you need.", q: "“Kaun si yojana milegi?”" },
      { icon: Sprout, t: "Grow", d: "A crop calendar with this week's tasks and weather advice: spray days, irrigation, frost, blight risk.", q: "“Kab spray karun?”" },
      { icon: ScanLine, t: "Protect", d: "Photo check for crop and animal diseases. Serious or notifiable cases go straight to the vet/KVK.", q: "“Patton pe bhure dhabbe hain”" },
      { icon: HandCoins, t: "Sell", d: "Mandi prices ranked by money in your hand after transport — not just the highest price. MSP shown.", q: "“Aloo kahan bechun?”" },
      { icon: Beef, t: "Livestock", d: "Vaccination and deworming reminders for cows, buffaloes, goats and poultry; heat-stress alerts.", q: "“Gaay ka teeka kab hai?”" },
    ],
    saathiEyebrow: "Kisan Saathi", saathiTitle: "Talk to it like you would talk to a helpful person",
    saathiPoints: [
      [Mic, "Speak or type in Hindi, English or Hinglish — it answers aloud too."],
      [Languages, "Ask in any order: prices, then weather, then a scheme. It keeps up and remembers your crop."],
      [Camera, "Say “check my cow” and send a photo. Send a leaf by mistake? It notices and asks."],
      [BookCheck, "Answers come from verified guides with sources; when unsure it says so and points to your KVK."],
      [ShieldCheck, "Refuses harmful or banned-chemical requests and shows helplines when someone is in distress."],
    ],
    chat: [
      ["u", "aloo ka bhav kya hai?"],
      ["a", "Potato in Uttar Pradesh: ₹1,050–1,420/qtl across 18 mandis. Best after transport: Agra (₹1,380/qtl in hand, 12 km)."],
      ["u", "I want to check my cow"],
      ["a", "Sure — send a clear photo of the affected part in daylight."],
      ["u", "📷 photo"],
      ["a", "Wait — this looks like a leaf, not an animal. Check it as a crop, or send your cow's photo?"],
    ],
    trustTitle: "Built for real villages, not perfect conditions",
    trustCards: [
      [WifiOff, "Works without internet", "Compact on-phone models answer confident cases offline. Uncertain ones wait for the cloud — never a confident wrong guess."],
      [CloudSun, "Live local data", "Weather from Open-Meteo, mandi prices from Agmarknet (data.gov.in), crop calendars and scheme rules from official sources."],
      [ShieldCheck, "Safe by design", "No medicine or pesticide doses from AI. Prompt-injection and PII filters. Notifiable diseases escalated to vets."],
      [CloudOff, "Private", "Your phone number and photos are never sent to AI services; farm records stay with your account."],
    ],
    howTitle: "How it works", how: [["Sign in with your phone", "OTP + 4-digit PIN. Or open a demo account in one tap."],
      ["Tell us about your farm", "District, land, water, crops and animals — one minute, all optional."],
      ["Ask, check, plan, sell", "Use Kisan Saathi or the pages. Everything is in your language."]],
    faqTitle: "Questions farmers ask",
    faq: [["Is it free?", "Yes. Agri-Vision is free for farmers. It uses free public data and free-tier AI with strict limits."],
          ["Does it work without internet?", "Photo checks for common diseases work offline. Weather, live mandi prices and web answers need internet; saved prices are shown when offline."],
          ["Can it replace my vet or KVK?", "No. It helps you act early and know what to ask. For serious or notifiable disease and for any dose, it always sends you to a vet or KVK."],
          ["Which crops and animals?", "15 major crops for planning and selling, common leaf diseases of tomato, potato, maize and more, and cattle diseases like lumpy skin and FMD."]],
    ctaTitle: "See it working in under a minute", ctaSub: "Open a demo farm — Ramesh in Agra (English) or Sunita in Nashik (Hindi) — with crops, animals and history already set up.",
  },
  hi: {
    eyebrow: "भारत के छोटे किसानों के लिए · हिंदी और अंग्रेज़ी",
    title: "हर किसान की जेब में एक भरोसेमंद खेती सलाहकार।",
    sub: "एक फोटो से बीमार पत्ती या पशु की जाँच करें, बिना इंटरनेट भी। किसान साथी से कुछ भी पूछें — क्या उगाएं, आज का मौसम, सरकारी योजनाएं या किस मंडी में सबसे ज़्यादा पैसा मिलेगा — लिखकर या बोलकर।",
    demo: "लाइव डेमो देखें", signup: "मुफ़्त खाता बनाएं", noLogin: "डेमो के लिए साइन-अप ज़रूरी नहीं",
    trust: ["बिना इंटरनेट भी चलता है", "हिंदी और अंग्रेज़ी, बोलकर या लिखकर", "किसानों के लिए मुफ़्त", "अंदाज़ा नहीं — पता न हो तो साफ़ बताता है"],
    statsTitle: "दावे नहीं, मापे गए नतीजे",
    stats: [["94.5%", "फसल रोग पहचान सटीकता"], ["1.3 ms", "लैपटॉप CPU पर मॉडल का समय (13× तेज़)"],
            ["100%", "सुरक्षा जाँच में हानिकारक सवाल रोके"], ["+₹101/क्विं.", "नज़दीकी मंडी से ज़्यादा (औसत)"]],
    cycleEyebrow: "पूरे मौसम के लिए एक ऐप", cycleTitle: "फसल चुनने से लेकर सबसे अच्छे दाम तक",
    cycle: [
      { icon: Tractor, t: "योजना", d: "आपके राज्य, मौसम, पानी और ज़मीन के हिसाब से अच्छी फसलें — अनुमानित कमाई और जोखिम के साथ।", q: "“इस रबी में क्या बोऊं?”" },
      { icon: Landmark, t: "योजनाएं", d: "पीएम-किसान, फसल बीमा, KCC लोन, सोलर पंप — आप किसके पात्र हैं और कौन से कागज़ चाहिए।", q: "“कौन सी योजना मिलेगी?”" },
      { icon: Sprout, t: "बढ़त", d: "फसल कैलेंडर, इस हफ्ते के काम और मौसम सलाह: छिड़काव, सिंचाई, पाला, झुलसा।", q: "“कब स्प्रे करूँ?”" },
      { icon: ScanLine, t: "बचाव", d: "फसल और पशु रोग की फोटो जाँच। गंभीर मामले सीधे पशु-चिकित्सक/KVK को।", q: "“पत्तों पर भूरे धब्बे हैं”" },
      { icon: HandCoins, t: "बिक्री", d: "भाड़ा काटकर हाथ में आने वाले पैसे के हिसाब से मंडियाँ — MSP के साथ।", q: "“आलू कहाँ बेचूँ?”" },
      { icon: Beef, t: "पशुपालन", d: "गाय, भैंस, बकरी, मुर्गी के टीके और कृमिनाशक की याद; गर्मी की चेतावनी।", q: "“गाय का टीका कब है?”" },
    ],
    saathiEyebrow: "किसान साथी", saathiTitle: "वैसे ही बात करें जैसे किसी मददगार इंसान से करते हैं",
    saathiPoints: [
      [Mic, "हिंदी, अंग्रेज़ी या हिंग्लिश में बोलें या लिखें — जवाब बोलकर भी सुनाता है।"],
      [Languages, "किसी भी क्रम में पूछें: भाव, फिर मौसम, फिर योजना। आपकी फसल याद रखता है।"],
      [Camera, "“मेरी गाय जाँचो” कहें और फोटो भेजें। गलती से पत्ती भेज दी? वह पहचानकर पूछता है।"],
      [BookCheck, "जवाब जाँची हुई जानकारी से, स्रोत के साथ; पक्का न हो तो साफ़ बताकर KVK भेजता है।"],
      [ShieldCheck, "हानिकारक या प्रतिबंधित रसायन वाले सवाल रोकता है; परेशानी में हेल्पलाइन बताता है।"],
    ],
    chat: [
      ["u", "आलू का भाव क्या है?"],
      ["a", "उत्तर प्रदेश में आलू: 18 मंडियों में ₹1,050–1,420/क्विंटल। भाड़ा काटकर सबसे अच्छी: आगरा (₹1,380 हाथ में, 12 किमी)।"],
      ["u", "मेरी गाय की जाँच करनी है"],
      ["a", "ज़रूर — दिन की रोशनी में खराब हिस्से की साफ़ फोटो भेजें।"],
      ["u", "📷 फोटो"],
      ["a", "रुकिए — यह पत्ती की फोटो लगती है, पशु की नहीं। फसल के रूप में जाँचें या गाय की फोटो भेजें?"],
    ],
    trustTitle: "असली गाँवों के लिए बना, आदर्श हालात के लिए नहीं",
    trustCards: [
      [WifiOff, "बिना इंटरनेट", "फोन पर छोटे मॉडल पक्के मामलों का जवाब ऑफ़लाइन देते हैं। अनिश्चित मामलों में कभी गलत भरोसा नहीं।"],
      [CloudSun, "स्थानीय ताज़ा डेटा", "Open-Meteo से मौसम, एगमार्कनेट (data.gov.in) से मंडी भाव, सरकारी स्रोतों से फसल कैलेंडर और योजनाएं।"],
      [ShieldCheck, "सुरक्षित", "AI से दवा या कीटनाशक की मात्रा नहीं। गोपनीयता और दुरुपयोग फ़िल्टर। गंभीर रोग पशु-चिकित्सक को।"],
      [CloudOff, "निजी", "आपका फोन नंबर और फोटो AI सेवाओं को नहीं भेजे जाते; रिकॉर्ड आपके खाते में रहते हैं।"],
    ],
    howTitle: "कैसे काम करता है", how: [["फोन नंबर से लॉगिन", "OTP + 4 अंकों का PIN। या एक टैप में डेमो खाता।"],
      ["अपने खेत के बारे में बताएं", "ज़िला, ज़मीन, पानी, फसलें और पशु — एक मिनट, सब वैकल्पिक।"],
      ["पूछें, जाँचें, योजना बनाएं, बेचें", "किसान साथी या पेज इस्तेमाल करें। सब आपकी भाषा में।"]],
    faqTitle: "किसानों के सवाल",
    faq: [["क्या यह मुफ़्त है?", "हाँ। Agri-Vision किसानों के लिए मुफ़्त है।"],
          ["क्या बिना इंटरनेट चलेगा?", "आम रोगों की फोटो जाँच ऑफ़लाइन चलती है। मौसम, ताज़ा भाव और वेब जवाब के लिए इंटरनेट चाहिए; ऑफ़लाइन में सहेजे भाव दिखते हैं।"],
          ["क्या यह पशु-चिकित्सक/KVK की जगह लेगा?", "नहीं। यह जल्दी कदम उठाने में मदद करता है। गंभीर रोग और दवा की मात्रा के लिए हमेशा डॉक्टर/KVK के पास भेजता है।"],
          ["कौन सी फसलें और पशु?", "योजना और बिक्री के लिए 15 मुख्य फसलें, टमाटर-आलू-मक्का आदि के आम रोग, और लम्पी स्किन, खुरपका-मुंहपका जैसे पशु रोग।"]],
    ctaTitle: "एक मिनट में चलता हुआ देखें", ctaSub: "डेमो खेत खोलें — आगरा के रमेश (अंग्रेज़ी) या नासिक की सुनीता (हिंदी) — फसलें, पशु और इतिहास पहले से तैयार।",
  },
};

/** Extra copy for the problem band and the interactive season tour. */
const X = {
  en: {
    problemEyebrow: "The problem", problemTitle: "A farmer loses a crop for want of one good answer at the right time",
    problems: [["1 expert", "for ~1,000 farmers — extension officers can't reach every village in time."],
               ["Language", "most advice apps are English-first and text-heavy; many farmers prefer to speak Hindi."],
               ["Connectivity", "fields have patchy internet, so cloud-only tools fail exactly when they're needed."]],
    tourHint: "Tap a stage to see it", openApp: "See it in the demo",
    hero2: "Photo check", heroDx: "Early blight · Tomato", heroSure: "92% sure", heroAct: "Remove lower leaves, spray after 2 dry days. Ask KVK for the dose.",
    weather: "Rain likely Thu — skip spraying", livePrice: "Live mandi prices",
  },
  hi: {
    problemEyebrow: "समस्या", problemTitle: "सही समय पर एक सही जवाब न मिलने से किसान की फसल चली जाती है",
    problems: [["1 विशेषज्ञ", "लगभग 1,000 किसानों पर — कृषि अधिकारी हर गाँव समय पर नहीं पहुँच पाते।"],
               ["भाषा", "ज़्यादातर ऐप अंग्रेज़ी और लंबे लेख वाले हैं; कई किसान हिंदी में बोलना पसंद करते हैं।"],
               ["इंटरनेट", "खेत में नेटवर्क कमज़ोर होता है, इसलिए सिर्फ ऑनलाइन चलने वाले ऐप ज़रूरत के समय फेल होते हैं।"]],
    tourHint: "देखने के लिए किसी चरण पर टैप करें", openApp: "डेमो में देखें",
    hero2: "फोटो जाँच", heroDx: "अगेती झुलसा · टमाटर", heroSure: "92% भरोसा", heroAct: "नीचे की पत्तियाँ हटाएं, 2 सूखे दिन बाद छिड़काव। मात्रा KVK से पूछें।",
    weather: "गुरुवार बारिश संभव — छिड़काव न करें", livePrice: "ताज़ा मंडी भाव",
  },
};

/** A small, honest preview of what each stage looks like inside the app. */
function StagePreview({ i, hi }: { i: number; hi: boolean }) {
  const row = "flex items-center justify-between rounded-lg bg-paper px-3 py-2 text-sm";
  const views = [
    <div key="plan" className="space-y-2">
      {[["Mustard · सरसों", "₹38,000/acre", 92], ["Wheat · गेहूं", "₹31,500/acre", 86], ["Chickpea · चना", "₹27,000/acre", 78]].map(([n, v, sc], k) => (
        <div key={n as string} className={row}><span className="font-semibold">{k === 0 && "🏆 "}{n}</span><span className="text-leaf">{v} <span className="text-ink-3">· {sc}/100</span></span></div>
      ))}
    </div>,
    <div key="schemes" className="space-y-2">
      {[["PM-KISAN", "₹6,000/yr", true], ["PMFBY crop insurance", "Low premium", true], ["PM-KUSUM solar pump", "Up to 60% subsidy", false]].map(([n, v, ok]) => (
        <div key={n as string} className={row}><span className="font-semibold">{n}</span><span className={ok ? "text-leaf" : "text-amber"}>{ok ? "✓ " : "? "}{v}</span></div>
      ))}
    </div>,
    <div key="grow" className="space-y-2">
      <div className="h-2 rounded-full bg-paper-3"><div className="h-2 w-[46%] rounded-full bg-leaf" /></div>
      <p className="text-xs text-ink-3">{hi ? "दिन 58/125 · बढ़वार" : "Day 58 of 125 · Vegetative"}</p>
      {[["Second irrigation", "due"], ["Top-dress urea", "overdue"]].map(([t, st]) => (
        <div key={t} className={row}><span>{t}</span><span className={st === "overdue" ? "text-brick" : "text-amber"}>{st}</span></div>
      ))}
    </div>,
    <div key="protect" className="flex items-center gap-3">
      <div className="size-20 shrink-0 overflow-hidden rounded-xl bg-leaf-50"><BlightLeaf className="scale-110" /></div>
      <div className="text-sm"><p className="font-bold">Early blight · Tomato</p><p className="text-leaf">92% sure</p><p className="text-ink-3">{hi ? "इलाज + बचाव, गंभीर हो तो KVK" : "Treatment, prevention, KVK if severe"}</p></div>
    </div>,
    <div key="sell" className="space-y-2">
      {[["Agra", "₹1,380", "12 km"], ["Firozabad", "₹1,340", "44 km"], ["Mathura", "₹1,310", "58 km"]].map(([m, v, d], k) => (
        <div key={m} className={cn(row, k === 0 && "ring-1 ring-leaf")}><span className="font-semibold">{m} <span className="text-xs text-ink-3">{d}</span></span><span className="font-bold text-leaf">{v}/qtl {hi ? "हाथ में" : "in hand"}</span></div>
      ))}
    </div>,
    <div key="live" className="space-y-2">
      {[["Gauri (cow)", "FMD vaccine", "due"], ["Goat ×4", "Deworming", "ok"], ["Buffalo", "HS vaccine", "overdue"]].map(([a, t, st]) => (
        <div key={a} className={row}><span><b>{a}</b> · {t}</span><span className={st === "overdue" ? "text-brick" : st === "due" ? "text-amber" : "text-leaf"}>{st}</span></div>
      ))}
    </div>,
  ];
  return views[i];
}

export function Landing() {
  const { lang } = useI18n();
  const c = C[lang];
  const x = X[lang];
  const hi = lang === "hi";
  const [stage, setStage] = useState(0);
  const f = c.cycle[stage];
  return (
    <main id="main">
      {/* 1 · Hero: promise on the left, the product doing its job on the right */}
      <section className="relative overflow-hidden bg-forest-900 text-white">
        <div aria-hidden className="pointer-events-none absolute inset-0 opacity-20"><FieldContours /></div>
        <div aria-hidden className="pointer-events-none absolute -top-40 -right-20 size-[34rem] rounded-full bg-ochre/20 blur-3xl" />
        <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-6 pt-14 pb-20 lg:grid-cols-[1.1fr_1fr] lg:pt-20 lg:pb-24">
          <div>
            <p className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-bold text-ochre-100">
              <span className="size-1.5 rounded-full bg-ochre" /> {c.eyebrow}
            </p>
            <h1 className="mt-5 text-[2.5rem] leading-[1.08] font-semibold !text-white sm:text-[3.4rem]">{c.title}</h1>
            <p className="mt-5 max-w-xl text-lg leading-relaxed text-[#c9d6cc]">{c.sub}</p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Button href="/login?demo=1" size="lg" variant="accent">{c.demo} <ArrowRight /></Button>
              <Button href="/login?mode=signup" size="lg" variant="outline" className="border-white/30 bg-transparent text-white hover:bg-white/10">{c.signup}</Button>
            </div>
            <p className="mt-3 text-sm text-[#9fb2a5]">{c.noLogin}</p>
            <ul className="mt-8 grid max-w-lg grid-cols-2 gap-x-6 gap-y-2.5 text-sm font-semibold text-[#dbe5dd]">
              {c.trust.map((t) => <li key={t} className="flex items-start gap-2"><CheckCircle2 className="mt-0.5 size-4 shrink-0 text-ochre" /> {t}</li>)}
            </ul>
          </div>
          <HeroVisual x={x} />
        </div>
      </section>

      {/* 2 · Why it matters */}
      <section className="mx-auto max-w-6xl px-6 py-20">
        <Reveal>
          <p className="text-xs font-bold tracking-widest text-ochre-700 uppercase">{x.problemEyebrow}</p>
          <h2 className="mt-2 max-w-3xl text-3xl font-semibold sm:text-4xl">{x.problemTitle}</h2>
        </Reveal>
        <div className="mt-10 grid gap-4 md:grid-cols-3">
          {x.problems.map(([k, v], i) => (
            <Reveal key={k} delay={i * 0.06}>
              <div className="h-full border-t-2 border-leaf pt-5">
                <p className="font-display text-3xl font-semibold text-leaf">{k}</p>
                <p className="mt-2 text-ink-2">{v}</p>
              </div>
            </Reveal>
          ))}
        </div>
      </section>

      {/* 3 · The season, one stage at a time (interactive) */}
      <section id="features" className="border-y border-line bg-surface">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <Reveal>
            <p className="text-xs font-bold tracking-widest text-ochre-700 uppercase">{c.cycleEyebrow}</p>
            <h2 className="mt-2 max-w-2xl text-3xl font-semibold sm:text-4xl">{c.cycleTitle}</h2>
            <p className="mt-2 text-sm text-ink-3">{x.tourHint}</p>
          </Reveal>
          <div role="tablist" aria-label={c.cycleTitle} className="mt-8 flex gap-2 overflow-x-auto pb-2">
            {c.cycle.map((s, i) => (
              <button key={s.t} role="tab" aria-selected={stage === i} onClick={() => setStage(i)}
                      className={cn("flex shrink-0 items-center gap-2 rounded-full border px-4 py-2 text-sm font-bold transition-colors",
                        stage === i ? "border-leaf bg-leaf text-paper" : "border-line bg-paper text-ink-2 hover:border-leaf")}>
                <span className={cn("text-xs", stage === i ? "text-leaf-100" : "text-ink-3")}>0{i + 1}</span><s.icon className="size-4" /> {s.t}
              </button>
            ))}
          </div>
          <AnimatePresence mode="wait">
            <motion.div key={stage} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.25 }}
                        className="mt-6 grid items-center gap-8 rounded-3xl border border-line bg-paper-2 p-6 sm:p-8 lg:grid-cols-2">
              <div>
                <span className="flex size-12 items-center justify-center rounded-xl bg-leaf text-paper"><f.icon className="size-6" /></span>
                <h3 className="mt-4 text-2xl font-semibold">{f.t}</h3>
                <p className="mt-2 text-lg leading-relaxed text-ink-2">{f.d}</p>
                <p className="mt-4 inline-block rounded-lg bg-surface px-3 py-2 text-sm text-ink-2 italic">{hi ? "साथी से पूछें: " : "Ask Saathi: "}{f.q}</p>
                <div className="mt-5"><Button href="/login?demo=1" variant="outline" size="sm">{x.openApp} <ArrowRight /></Button></div>
              </div>
              <div className="rounded-2xl border border-line bg-surface p-4 shadow-[var(--shadow-soft)]"><StagePreview i={stage} hi={hi} /></div>
            </motion.div>
          </AnimatePresence>
        </div>
      </section>

      {/* 4 · Kisan Saathi */}
      <section id="saathi" className="mx-auto grid max-w-6xl items-center gap-12 px-6 py-20 lg:grid-cols-2">
        <Reveal>
          <p className="text-xs font-bold tracking-widest text-ochre-700 uppercase">{c.saathiEyebrow}</p>
          <h2 className="mt-2 text-3xl font-semibold sm:text-4xl">{c.saathiTitle}</h2>
          <ul className="mt-8 space-y-5">
            {c.saathiPoints.map(([Icon, text], i) => {
              const I = Icon as typeof Mic;
              return (
                <li key={i} className="flex gap-4">
                  <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-ochre-50 text-ochre-700"><I className="size-5" /></span>
                  <p className="pt-2 text-ink-2">{text as string}</p>
                </li>
              );
            })}
          </ul>
        </Reveal>
        <Reveal delay={0.1}><PhoneMock chat={c.chat} /></Reveal>
      </section>

      {/* 5 · Built for real conditions */}
      <section className="bg-surface">
        <div className="mx-auto max-w-6xl border-t border-line px-6 py-20">
          <h2 className="max-w-2xl text-3xl font-semibold sm:text-4xl">{c.trustTitle}</h2>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {c.trustCards.map(([Icon, t, d], i) => {
              const I = Icon as typeof Mic;
              return (
                <Reveal key={t as string} delay={i * 0.05}>
                  <div className="h-full rounded-2xl border border-line bg-paper p-5">
                    <I className="size-6 text-leaf" />
                    <h3 className="mt-3 font-sans text-base font-bold">{t as string}</h3>
                    <p className="mt-1.5 text-sm leading-relaxed text-ink-2">{d as string}</p>
                  </div>
                </Reveal>
              );
            })}
          </div>
        </div>
      </section>

      {/* 6 · Evidence */}
      <section id="evidence" className="bg-forest-900 text-white">
        <div className="mx-auto max-w-6xl px-6 py-16">
          <p className="text-xs font-bold tracking-widest text-ochre-100 uppercase">{c.statsTitle}</p>
          <div className="mt-8 grid grid-cols-2 gap-8 lg:grid-cols-4">
            {c.stats.map(([v, l]) => (
              <div key={l} className="border-l border-white/15 pl-4">
                <p className="font-display text-3xl font-semibold !text-white sm:text-4xl">{v}</p>
                <p className="mt-1 text-sm text-[#b9c7bd]">{l}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 7 · How to start */}
      <section id="how" className="mx-auto max-w-6xl px-6 py-20">
        <h2 className="text-3xl font-semibold sm:text-4xl">{c.howTitle}</h2>
        <ol className="mt-10 grid gap-6 md:grid-cols-3">
          {c.how.map(([t, d], i) => (
            <li key={t} className="relative rounded-2xl border border-line bg-surface p-6">
              <span className="flex size-10 items-center justify-center rounded-full bg-leaf font-display text-lg font-semibold text-paper">{i + 1}</span>
              <h3 className="mt-4 font-sans text-lg font-bold">{t}</h3>
              <p className="mt-1.5 text-ink-2">{d}</p>
            </li>
          ))}
        </ol>
      </section>

      {/* 8 · FAQ */}
      <section className="mx-auto max-w-3xl px-6 pb-20">
        <h2 className="text-3xl font-semibold">{c.faqTitle}</h2>
        <div className="mt-6 divide-y divide-line rounded-2xl border border-line bg-surface">
          {c.faq.map(([q, a]) => (
            <details key={q} className="group px-5 py-4">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-semibold">
                {q} <span className="text-ink-3 transition-transform group-open:rotate-45">+</span>
              </summary>
              <p className="mt-2 text-ink-2">{a}</p>
            </details>
          ))}
        </div>
      </section>

      {/* 9 · CTA */}
      <section className="px-6 pb-20">
        <div className="relative mx-auto flex max-w-6xl flex-col items-start justify-between gap-6 overflow-hidden rounded-3xl bg-leaf px-8 py-12 text-white md:flex-row md:items-center">
          <div aria-hidden className="pointer-events-none absolute -right-10 -bottom-16 size-64 opacity-20"><Seedling /></div>
          <div className="relative max-w-2xl">
            <h2 className="text-3xl font-semibold !text-white">{c.ctaTitle}</h2>
            <p className="mt-2 text-leaf-100">{c.ctaSub}</p>
          </div>
          <Button href="/login?demo=1" size="lg" variant="accent" className="relative">{c.demo} <ArrowRight /></Button>
        </div>
      </section>
    </main>
  );
}

function HeroVisual({ x }: { x: (typeof X)["en"] }) {
  return (
    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
                className="relative mx-auto w-full max-w-md" aria-hidden>
      <div className="rounded-3xl bg-surface p-4 text-ink shadow-[0_40px_90px_-30px_rgb(0_0_0/0.6)]">
        <p className="flex items-center gap-2 text-xs font-bold text-ink-3 uppercase"><ScanLine className="size-4 text-leaf" /> {x.hero2}</p>
        <div className="relative mt-3 aspect-[4/3] overflow-hidden rounded-2xl bg-leaf-50">
          <BlightLeaf className="scale-[1.15]" />
          <motion.div className="absolute inset-x-0 h-10 bg-gradient-to-b from-transparent via-ochre/40 to-transparent"
                      animate={{ top: ["-10%", "100%"] }} transition={{ repeat: Infinity, duration: 2.6, ease: "easeInOut" }} />
        </div>
        <div className="mt-3 flex items-start justify-between gap-3">
          <div><p className="font-bold">{x.heroDx}</p><p className="text-sm text-ink-2">{x.heroAct}</p></div>
          <span className="shrink-0 rounded-full bg-leaf-50 px-2.5 py-1 text-xs font-bold text-leaf">{x.heroSure}</span>
        </div>
      </div>
      <motion.div initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.6 }}
                  className="absolute -bottom-6 -left-4 hidden rounded-2xl border border-line bg-surface p-3 text-ink shadow-[var(--shadow-lift)] sm:block">
        <p className="flex items-center gap-2 text-xs font-bold text-ink-3"><BadgeIndianRupee className="size-4 text-ochre" /> {x.livePrice}</p>
        <p className="mt-1 text-sm font-bold">Agra · ₹1,380/qtl</p>
      </motion.div>
      <motion.div initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.8 }}
                  className="absolute -top-5 -right-3 hidden rounded-2xl border border-line bg-surface p-3 text-ink shadow-[var(--shadow-lift)] sm:block">
        <p className="flex items-center gap-2 text-xs font-bold text-ink-3"><CloudSun className="size-4 text-sky" /> Open-Meteo</p>
        <p className="mt-1 text-sm font-bold">{x.weather}</p>
      </motion.div>
    </motion.div>
  );
}

function PhoneMock({ chat }: { chat: string[][] }) {
  return (
    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
                className="relative mx-auto w-full max-w-sm" aria-hidden>
      <div className="rounded-[2rem] border border-line-2 bg-surface p-3 shadow-[0_30px_80px_-30px_rgb(13_35_24/0.45)]">
        <div className="flex items-center justify-between rounded-t-[1.4rem] bg-leaf px-4 py-3 text-white">
          <span className="text-sm font-bold">Kisan Saathi</span>
          <span className="flex items-center gap-1 text-xs text-leaf-100"><Mic className="size-3.5" /> हिंदी · EN</span>
        </div>
        <div className="space-y-2.5 bg-paper px-3 py-4">
          {chat.map(([who, text], i) => (
            <motion.p key={i} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.35 + i * 0.25 }}
                      className={cn("max-w-[85%] rounded-2xl px-3 py-2 text-[0.8rem] leading-snug",
                        who === "u" ? "ml-auto rounded-br-sm bg-leaf text-white" : "rounded-bl-sm border border-line bg-surface text-ink")}>
              {text}
            </motion.p>
          ))}
        </div>
        <div className="flex items-center gap-2 rounded-b-[1.4rem] border-t border-line bg-surface px-3 py-2.5">
          <span className="flex-1 rounded-full bg-paper-2 px-3 py-1.5 text-xs text-ink-3">Ask anything…</span>
          <Camera className="size-4 text-ink-3" />
          <span className="flex size-7 items-center justify-center rounded-full bg-leaf text-white"><Mic className="size-3.5" /></span>
        </div>
      </div>
      <div className="absolute -bottom-6 -left-6 hidden rounded-2xl border border-line bg-surface p-3 shadow-[var(--shadow-lift)] sm:block">
        <p className="flex items-center gap-2 text-xs font-bold text-ink-3"><BadgeIndianRupee className="size-4 text-ochre" /> Best mandi</p>
        <p className="mt-1 text-sm font-bold">Agra · ₹1,380/qtl</p>
      </div>
    </motion.div>
  );
}
