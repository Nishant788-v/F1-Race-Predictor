import { ExternalLink, Flag, ImageOff } from "lucide-react";
import { useEffect, useState } from "react";
import type { CSSProperties } from "react";

type PortraitState = { image?: string; source?: string; unavailable: boolean };

function wikipediaTitle(name: string) {
  const knownTitles: Record<string, string> = {
    "Kimi Antonelli": "Andrea_Kimi_Antonelli",
    "George Russell": "George_Russell_(racing_driver)",
    "Alexander Albon": "Alex_Albon",
    "Nico Hulkenberg": "Nico_Hülkenberg",
    "Carlos Sainz": "Carlos_Sainz_Jr.",
    "Rafael Camara": "Rafael_Câmara",
    "Ryo Hirakawa": "Ryō_Hirakawa",
    "Gabriel Bortoleto": "Gabriel_Bortoleto",
    "Franco Colapinto": "Franco_Colapinto",
    "Isack Hadjar": "Isack_Hadjar",
    "Arvid Lindblad": "Arvid_Lindblad",
  };
  return knownTitles[name] ?? name.replace(/\s+/g, "_");
}

function useWikipediaPortrait(name: string) {
  const [state, setState] = useState<PortraitState>({ unavailable: false });
  useEffect(() => {
    const controller = new AbortController();
    setState({ unavailable: false });
    fetch(`https://en.wikipedia.org/api/rest_v1/page/summary/${encodeURIComponent(wikipediaTitle(name))}`, { signal: controller.signal })
      .then((response) => response.ok ? response.json() : Promise.reject(new Error("No source image")))
      .then((summary: { thumbnail?: { source?: string }; content_urls?: { desktop?: { page?: string } } }) => {
        if (!summary.thumbnail?.source || !summary.content_urls?.desktop?.page) throw new Error("No source image");
        setState({ image: summary.thumbnail.source, source: summary.content_urls.desktop.page, unavailable: false });
      })
      .catch((error: unknown) => {
        if ((error as { name?: string }).name !== "AbortError") setState({ unavailable: true });
      });
    return () => controller.abort();
  }, [name]);
  return state;
}

export function DriverPortrait({ name, number, className = "" }: { name: string; number: number; className?: string }) {
  const { image, source, unavailable } = useWikipediaPortrait(name);
  const [imageFailed, setImageFailed] = useState(false);

  useEffect(() => {
    setImageFailed(false);
  }, [name, image]);

  const initial = name.split(" ").map((part) => part[0]).join("").slice(0, 2);
  const showFallback = unavailable || imageFailed || !image;

  return <div className={`driver-portrait ${className}`}>
    {showFallback ? <div className="portrait-fallback" aria-label={`No verified portrait available for ${name}`}><ImageOff size={18} /><b>{initial}</b><span>#{number}</span></div> : <img key={image} src={image} alt={`${name} media supplied by linked Wikipedia source`} onError={() => setImageFailed(true)} />}
    {source && !showFallback ? <a className="media-source" href={source} target="_blank" rel="noreferrer" aria-label={`Open ${name} media source`}><ExternalLink size={11} /></a> : null}
  </div>;
}

const teamColours: Record<string, string> = {
  Mercedes: "#27f4d2", Ferrari: "#e8002d", McLaren: "#ff8000", "Red Bull Racing": "#3671c6",
  "Red Bull": "#3671c6", "Racing Bulls": "#6692ff", "RB F1 Team": "#6692ff", Alpine: "#ff87bc", "Alpine F1 Team": "#ff87bc", "Haas F1 Team": "#b6babd", Audi: "#bb0a30",
  Williams: "#1868db", "Aston Martin": "#229971", Cadillac: "#b6a16b", "Cadillac F1 Team": "#b6a16b",
};

export function TeamMark({ team }: { team: string }) {
  const initials = team.split(" ").map((part) => part[0]).join("").slice(0, 3);
  return <span className="team-mark" style={{ "--team-colour": teamColours[team] ?? "#6b7280" } as CSSProperties} aria-label={`${team} text brand fallback`}>{initials}</span>;
}

export function teamColour(team: string) {
  return teamColours[team] ?? "#6b7280";
}

const nationalityFlags: Record<string, string> = {
  Argentine: "🇦🇷", Australian: "🇦🇺", Brazilian: "🇧🇷", British: "🇬🇧", Canadian: "🇨🇦",
  Dutch: "🇳🇱", Finnish: "🇫🇮", French: "🇫🇷", German: "🇩🇪", Italian: "🇮🇹", Mexican: "🇲🇽",
  Monegasque: "🇲🇨", "New Zealander": "🇳🇿", Spanish: "🇪🇸", Thai: "🇹🇭",
};

export function NationalityFlag({ nationality }: { nationality: string }) {
  const flag = nationalityFlags[nationality];
  return flag ? <span className="nationality-flag" aria-label={nationality}>{flag}</span> : null;
}

const countryFlags: Record<string, string> = {
  Australia: "🇦🇺", Austria: "🇦🇹", Azerbaijan: "🇦🇿", Bahrain: "🇧🇭", Belgium: "🇧🇪", Brazil: "🇧🇷", Canada: "🇨🇦", China: "🇨🇳", Hungary: "🇭🇺", Italy: "🇮🇹", Japan: "🇯🇵", Malaysia: "🇲🇾", Mexico: "🇲🇽", Monaco: "🇲🇨", Netherlands: "🇳🇱", Qatar: "🇶🇦", "Saudi Arabia": "🇸🇦", Singapore: "🇸🇬", Spain: "🇪🇸", UAE: "🇦🇪", "United Arab Emirates": "🇦🇪", UK: "🇬🇧", "United Kingdom": "🇬🇧", USA: "🇺🇸", "United States": "🇺🇸",
};

export function CountryFlag({ country }: { country: string }) {
  const flag = countryFlags[country];
  return flag ? <span className="country-flag" aria-label={country}>{flag}</span> : null;
}

export function CircuitDiagram({
  name,
  location,
  image,
  className = "",
}: {
  name: string;
  location: string;
  image?: string;
  className?: string;
}) {
  const [imageFailed, setImageFailed] = useState(false);

  useEffect(() => {
    setImageFailed(false);
  }, [name, image]);

  if (!image || imageFailed) {
    return (
      <div className={`circuit-diagram circuit-diagram-fallback ${className}`} aria-label={`Track layout diagram unavailable for ${name}`}>
        <Flag size={24} />
        <strong>{location}</strong>
        <span>Track layout asset unavailable{image ? ` (${image})` : ""}.</span>
      </div>
    );
  }

  return (
    <div className={`circuit-diagram ${className}`}>
      <img
        key={image}
        src={image}
        alt={`${name} track layout diagram`}
        loading="lazy"
        onError={() => setImageFailed(true)}
      />
    </div>
  );
}
