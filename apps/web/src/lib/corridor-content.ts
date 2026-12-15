/** Descriptive (non-numeric) context per corridor for the globe panel. */
export const CORRIDOR_CONTENT: Record<
  string,
  { student: { en: string; hi: string }[]; nri: { en: string; hi: string }[]; rules: string[] }
> = {
  GBP: {
    student: [
      { en: "Tuition in term instalments", hi: "टर्म के हिसाब से ट्यूशन किस्तें" },
      { en: "Rent and council-tax-exempt housing", hi: "किराया और आवास" },
      { en: "Education-loan EMI back in India", hi: "भारत में एजुकेशन लोन EMI" },
    ],
    nri: [
      { en: "Family support to India", hi: "भारत में परिवार को सहायता" },
      { en: "NRE/NRO savings and SIPs", hi: "NRE/NRO बचत और SIP" },
    ],
    rules: ["IN-LRS-LIMIT", "IN-TCS-LRS", "IN-GST-FX-CONVERSION", "GB-STUDENT-WORK"],
  },
  USD: {
    student: [
      { en: "Semester tuition and fees", hi: "सेमेस्टर ट्यूशन और फ़ीस" },
      { en: "Health insurance mandated by the university", hi: "विश्वविद्यालय का अनिवार्य स्वास्थ्य बीमा" },
      { en: "On-campus income within limits", hi: "सीमा के भीतर ऑन-कैंपस आय" },
    ],
    nri: [
      { en: "Parents' support and medical bills", hi: "माता-पिता की सहायता और मेडिकल खर्च" },
      { en: "Home-loan EMI in India", hi: "भारत में होम लोन EMI" },
    ],
    rules: ["IN-LRS-LIMIT", "IN-TCS-LRS", "IN-FORM-A2", "US-F1-WORK"],
  },
  CAD: {
    student: [
      { en: "Tuition and GIC-funded living costs", hi: "ट्यूशन और GIC से रहने का खर्च" },
      { en: "Off-campus work within the weekly cap", hi: "साप्ताहिक सीमा में ऑफ़-कैंपस काम" },
    ],
    nri: [
      { en: "Family remittances", hi: "परिवार को पैसे भेजना" },
      { en: "NRO income repatriation", hi: "NRO आय का प्रत्यावर्तन" },
    ],
    rules: ["IN-LRS-LIMIT", "IN-TCS-LRS", "IN-NRO-REPATRIATION", "CA-STUDENT-WORK"],
  },
  AED: {
    student: [{ en: "Tuition at UAE campuses", hi: "UAE कैंपस में ट्यूशन" }],
    nri: [
      { en: "Monthly support to family in India", hi: "भारत में परिवार को मासिक सहायता" },
      { en: "EMIs and SIPs through NRE/NRO", hi: "NRE/NRO से EMI और SIP" },
      { en: "Residency days for Indian tax", hi: "भारतीय टैक्स के लिए रेज़िडेंसी दिन" },
    ],
    rules: ["AE-PERSONAL-TAX", "IN-NRE-NRO-TAX", "IN-TAX-RESIDENCY", "IN-NRO-REPATRIATION"],
  },
  AUD: {
    student: [
      { en: "Tuition and overseas student health cover", hi: "ट्यूशन और OSHC स्वास्थ्य बीमा" },
      { en: "Part-time work within the fortnightly cap", hi: "पखवाड़े की सीमा में पार्ट-टाइम काम" },
    ],
    nri: [{ en: "Family support and property EMIs", hi: "परिवार सहायता और संपत्ति EMI" }],
    rules: ["IN-LRS-LIMIT", "IN-TCS-LRS", "AU-STUDENT-WORK"],
  },
  EUR: {
    student: [
      { en: "Blocked account for living costs", hi: "रहने के खर्च के लिए ब्लॉक्ड अकाउंट" },
      { en: "Semester contribution", hi: "सेमेस्टर योगदान" },
    ],
    nri: [{ en: "Family remittances and NRE savings", hi: "परिवार को पैसे और NRE बचत" }],
    rules: ["IN-LRS-LIMIT", "IN-TCS-LRS", "DE-STUDENT-WORK"],
  },
};
