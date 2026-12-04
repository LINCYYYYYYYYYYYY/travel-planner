/** Picks a visual theme (photo search term and palette) from a destination name. */

export type ThemeId = "beach" | "hills" | "desert" | "backwaters" | "heritage" | "spiritual" | "island" | "city";

export interface Theme {
  id: ThemeId;
  /** Added to the destination name when searching for a backdrop photo. */
  photoQuery: string;
  /** Sky gradient shown until the photo loads, and behind it. */
  sky: [string, string];
  accent: string;
  tagline: string;
}

export const THEMES: Record<ThemeId, Theme> = {
  beach: { id: "beach", photoQuery: "beach palm trees sunset", sky: ["#ffb35c", "#18a6b5"], accent: "#0a7a74", tagline: "Sand, shacks and sunsets" },
  hills: { id: "hills", photoQuery: "mountains tea gardens mist", sky: ["#cfe8d5", "#2f7d5b"], accent: "#1f6b4a", tagline: "Mist, chai and winding roads" },
  desert: { id: "desert", photoQuery: "fort desert rajasthan", sky: ["#ffd28a", "#d9571f"], accent: "#c8501a", tagline: "Forts, dunes and royal evenings" },
  backwaters: { id: "backwaters", photoQuery: "backwaters houseboat coconut", sky: ["#bfe9c8", "#0f8a6a"], accent: "#0f8a6a", tagline: "Slow boats and green water" },
  heritage: { id: "heritage", photoQuery: "monument architecture heritage", sky: ["#ffd9a0", "#b5472d"], accent: "#b5472d", tagline: "Palaces, tombs and old stories" },
  spiritual: { id: "spiritual", photoQuery: "temple ghat river dawn", sky: ["#ffcf70", "#c2410c"], accent: "#c2410c", tagline: "Temples, ghats and aarti" },
  island: { id: "island", photoQuery: "island turquoise sea", sky: ["#9de3ea", "#0b6f8f"], accent: "#0b6f8f", tagline: "Clear water, far from everything" },
  city: { id: "city", photoQuery: "skyline street market", sky: ["#ffc98a", "#6b3fa0"], accent: "#6b3fa0", tagline: "Streets, food and noise" },
};

const RULES: [ThemeId, string][] = [
  ["island", "andaman nicobar lakshadweep havelock port blair"],
  ["backwaters", "kerala alleppey alappuzha kumarakom kochi cochin backwater"],
  ["beach", "goa kovalam varkala gokarna puri digha mahabalipuram pondicherry puducherry murudeshwar alibag diu"],
  ["hills", "ooty udhagamandalam coonoor kodaikanal munnar manali shimla mussoorie nainital darjeeling gangtok sikkim kashmir srinagar ladakh leh coorg kodagu wayanad dalhousie dharamshala himachal uttarakhand shillong meghalaya tawang kasol auli mcleodganj yercaud lansdowne"],
  ["desert", "jaipur jaisalmer jodhpur udaipur bikaner pushkar rajasthan kutch rann"],
  ["spiritual", "varanasi benares rishikesh haridwar tirupati amritsar ayodhya mathura vrindavan bodh gaya madurai rameswaram shirdi nashik dwarka"],
  ["heritage", "agra delhi hampi khajuraho mysore mysuru lucknow hyderabad bhopal gwalior orchha aurangabad"],
];

export function themeFor(name: string, state = ""): Theme {
  const tokens = new Set(`${name} ${state}`.toLowerCase().split(/[^a-z]+/));
  for (const [id, words] of RULES) {
    if (words.split(" ").some((w) => tokens.has(w))) return THEMES[id];
  }
  return THEMES.city;
}
