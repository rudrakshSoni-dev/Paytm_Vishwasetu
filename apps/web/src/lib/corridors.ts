export type CurrencyCode = "USD" | "GBP" | "CAD" | "AUD" | "AED" | "EUR";

export type City = {
  id: string;
  name: string;
  nameHi: string;
  lat: number;
  lng: number;
};

export type Corridor = {
  currency: CurrencyCode;
  country: string;
  countryCode: string;
  hub: City;
  /** Home city in India the arc originates from. */
  origin: City;
  symbol: string;
};

export const INDIA_CITIES = {
  mumbai: { id: "mumbai", name: "Mumbai", nameHi: "मुंबई", lat: 19.076, lng: 72.8777 },
  delhi: { id: "delhi", name: "New Delhi", nameHi: "नई दिल्ली", lat: 28.6139, lng: 77.209 },
  bengaluru: { id: "bengaluru", name: "Bengaluru", nameHi: "बेंगलुरु", lat: 12.9716, lng: 77.5946 },
} satisfies Record<string, City>;

export const INDIA_CENTER = { lat: 21.5, lng: 78.9 };

export const CORRIDORS: Corridor[] = [
  {
    currency: "GBP",
    country: "United Kingdom",
    countryCode: "GB",
    symbol: "£",
    hub: { id: "london", name: "London", nameHi: "लंदन", lat: 51.5072, lng: -0.1276 },
    origin: INDIA_CITIES.delhi,
  },
  {
    currency: "USD",
    country: "United States",
    countryCode: "US",
    symbol: "$",
    hub: { id: "new-york", name: "New York", nameHi: "न्यूयॉर्क", lat: 40.7128, lng: -74.006 },
    origin: INDIA_CITIES.mumbai,
  },
  {
    currency: "CAD",
    country: "Canada",
    countryCode: "CA",
    symbol: "C$",
    hub: { id: "toronto", name: "Toronto", nameHi: "टोरंटो", lat: 43.6532, lng: -79.3832 },
    origin: INDIA_CITIES.delhi,
  },
  {
    currency: "AED",
    country: "United Arab Emirates",
    countryCode: "AE",
    symbol: "AED ",
    hub: { id: "dubai", name: "Dubai", nameHi: "दुबई", lat: 25.2048, lng: 55.2708 },
    origin: INDIA_CITIES.mumbai,
  },
  {
    currency: "AUD",
    country: "Australia",
    countryCode: "AU",
    symbol: "A$",
    hub: { id: "sydney", name: "Sydney", nameHi: "सिडनी", lat: -33.8688, lng: 151.2093 },
    origin: INDIA_CITIES.bengaluru,
  },
  {
    currency: "EUR",
    country: "Germany",
    countryCode: "DE",
    symbol: "€",
    hub: { id: "frankfurt", name: "Frankfurt", nameHi: "फ़्रैंकफ़र्ट", lat: 50.1109, lng: 8.6821 },
    origin: INDIA_CITIES.bengaluru,
  },
];

export const corridorByCity = (cityId: string) => CORRIDORS.find((c) => c.hub.id === cityId);
export const corridorByCurrency = (currency: string) => CORRIDORS.find((c) => c.currency === currency);
