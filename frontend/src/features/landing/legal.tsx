"use client";

import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { useI18n } from "@/providers/language-provider";

type Doc = { title: string; updated: string; sections: [string, string[]][] };

const DOCS: Record<"about" | "privacy" | "terms", Record<"en" | "hi", Doc>> = {
  about: {
    en: { title: "About Agri-Vision", updated: "December 2026", sections: [
      ["The problem", ["Smallholder farmers often lack quick access to both agronomists and veterinarians. Existing apps are split by domain, need fast internet and are mostly in English."]],
      ["What we built", ["One bilingual app for crops and livestock across the season: plan what to grow, check eligibility for government schemes, track the crop week by week, check diseases from a photo, and sell where the money in hand is highest.",
                         "Kisan Saathi, a single assistant that understands Hindi, English and Hinglish by voice or text, ties it together."]],
      ["How it stays trustworthy", ["Compact fine-tuned vision models run on the device; uncertain or serious cases escalate instead of guessing. Answers cite verified guides, refuse doses, and abstain when the evidence is missing. Every claim on our home page comes from a reproducible evaluation in the project repository."]],
      ["Team", ["Built for the hackathon by a small team of AI/ML and software engineers. Feedback from farmers, KVKs and veterinary officers is welcome."]],
    ] },
    hi: { title: "Agri-Vision के बारे में", updated: "दिसंबर 2026", sections: [
      ["समस्या", ["छोटे किसानों को कृषि विशेषज्ञ और पशु-चिकित्सक दोनों तक जल्दी पहुँच नहीं मिलती। मौजूदा ऐप अलग-अलग हैं, तेज़ इंटरनेट माँगते हैं और ज़्यादातर अंग्रेज़ी में हैं।"]],
      ["हमने क्या बनाया", ["फसल और पशु के लिए पूरे मौसम का एक द्विभाषी ऐप: क्या उगाएं, सरकारी योजनाओं की पात्रता, हफ्ते-दर-हफ्ते फसल ट्रैकिंग, फोटो से रोग जाँच, और जहाँ हाथ में सबसे ज़्यादा पैसा आए वहाँ बिक्री।",
                           "किसान साथी — हिंदी, अंग्रेज़ी और हिंग्लिश समझने वाला एक सहायक — सबको जोड़ता है।"]],
      ["भरोसा कैसे", ["फोन पर छोटे मॉडल चलते हैं; अनिश्चित या गंभीर मामले आगे भेजे जाते हैं। जवाब जाँची हुई जानकारी से आते हैं, दवा की मात्रा नहीं देते, और सबूत न हो तो साफ़ मना करते हैं।"]],
      ["टीम", ["हैकाथॉन के लिए AI/ML और सॉफ़्टवेयर इंजीनियरों की छोटी टीम ने बनाया। किसानों, KVK और पशु-चिकित्सकों के सुझाव का स्वागत है।"]],
    ] },
  },
  privacy: {
    en: { title: "Privacy policy", updated: "December 2026", sections: [
      ["What we store", ["Your phone number, name, a salted hash of your PIN, the farm details you choose to share (district, land, water, crops, animals), your checks, tracked crops, animal records and Kisan Saathi conversations."]],
      ["What leaves your device", ["Photos are analysed on our server for your diagnosis. When an AI service (Google Gemini) is used, we first remove phone numbers, e-mails and ID numbers from your text; your phone number, name and photos are never sent to it. Weather and mandi lookups send only a place name."]],
      ["Safety records", ["Messages that suggest self-harm, harm to others or banned-chemical misuse are logged (with personal details removed) so a reviewer can follow up responsibly."]],
      ["Your choices", ["All farm details are optional. You can stop using the service at any time; contact the team to delete your account and records."]],
    ] },
    hi: { title: "गोपनीयता नीति", updated: "दिसंबर 2026", sections: [
      ["हम क्या रखते हैं", ["आपका फोन नंबर, नाम, PIN का सुरक्षित हैश, खेत की वह जानकारी जो आप देना चाहें, आपकी जाँचें, फसल ट्रैकिंग, पशु रिकॉर्ड और किसान साथी की बातचीत।"]],
      ["क्या बाहर जाता है", ["फोटो की जाँच हमारे सर्वर पर होती है। AI सेवा (Google Gemini) के इस्तेमाल से पहले फोन नंबर, ई-मेल और पहचान संख्या हटा दी जाती है; आपका नंबर, नाम और फोटो कभी नहीं भेजे जाते।"]],
      ["सुरक्षा रिकॉर्ड", ["आत्म-हानि, दूसरों को नुकसान या प्रतिबंधित रसायन से जुड़े संदेश (निजी जानकारी हटाकर) दर्ज होते हैं ताकि ज़िम्मेदारी से मदद हो सके।"]],
      ["आपकी पसंद", ["खेत की सारी जानकारी वैकल्पिक है। खाता और रिकॉर्ड हटाने के लिए टीम से संपर्क करें।"]],
    ] },
  },
  terms: {
    en: { title: "Terms of use", updated: "December 2026", sections: [
      ["Guidance, not a guarantee", ["Agri-Vision provides information to help you decide. It can be wrong. You remain responsible for decisions about your crops, animals and sales."]],
      ["Medicines and pesticides", ["The app never gives doses. Always follow the product label and the advice of your Krishi Vigyan Kendra or a registered veterinarian. Never use banned chemicals."]],
      ["Notifiable diseases", ["For suspected foot-and-mouth disease, lumpy skin disease, bird flu and other notifiable diseases, contact your veterinary officer immediately (1962 in many states)."]],
      ["Prices and schemes", ["Mandi prices come from public Agmarknet data and may be delayed; transport costs are estimates. Scheme rules change — confirm on the official portal before applying."]],
      ["Fair use", ["Do not misuse the service, attempt to break its safeguards, or use it to harm people, animals or property."]],
    ] },
    hi: { title: "उपयोग की शर्तें", updated: "दिसंबर 2026", sections: [
      ["सलाह, गारंटी नहीं", ["Agri-Vision निर्णय में मदद के लिए जानकारी देता है। यह गलत भी हो सकता है। फसल, पशु और बिक्री के फैसले आपकी ज़िम्मेदारी हैं।"]],
      ["दवा और कीटनाशक", ["ऐप कभी मात्रा नहीं बताता। हमेशा लेबल और KVK या पंजीकृत पशु-चिकित्सक की सलाह मानें। प्रतिबंधित रसायन कभी न इस्तेमाल करें।"]],
      ["सूचना-योग्य रोग", ["खुरपका-मुंहपका, लम्पी स्किन, बर्ड फ्लू आदि के शक पर तुरंत पशु-चिकित्सा अधिकारी से संपर्क करें (कई राज्यों में 1962)।"]],
      ["भाव और योजनाएं", ["मंडी भाव सार्वजनिक एगमार्कनेट डेटा से हैं और देर से आ सकते हैं; भाड़ा अनुमान है। योजना के नियम बदलते हैं — आवेदन से पहले सरकारी पोर्टल पर जाँचें।"]],
      ["सही उपयोग", ["सेवा का दुरुपयोग न करें और इसे किसी इंसान, पशु या संपत्ति को नुकसान के लिए न इस्तेमाल करें।"]],
    ] },
  },
};

export function LegalPage({ doc }: { doc: keyof typeof DOCS }) {
  const { lang } = useI18n();
  const d = DOCS[doc][lang];
  return (
    <>
      <SiteHeader />
      <main id="main" className="mx-auto w-full max-w-3xl px-6 py-14">
        <p className="text-xs font-bold tracking-widest text-ochre-700 uppercase">Agri-Vision</p>
        <h1 className="mt-2 text-4xl font-semibold">{d.title}</h1>
        <p className="mt-2 text-sm text-ink-3">{lang === "hi" ? "अपडेट" : "Updated"}: {d.updated}</p>
        <div className="mt-10 space-y-8">
          {d.sections.map(([h, ps]) => (
            <section key={h}>
              <h2 className="text-xl font-semibold">{h}</h2>
              {ps.map((p) => <p key={p.slice(0, 20)} className="mt-2 leading-relaxed text-ink-2">{p}</p>)}
            </section>
          ))}
        </div>
      </main>
      <SiteFooter />
    </>
  );
}
