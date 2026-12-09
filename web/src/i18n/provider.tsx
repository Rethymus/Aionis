"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
  useSyncExternalStore,
} from "react";
import { zh } from "./dict-zh";
import type { DictKey, Lang } from "./dict";

type I18nContextValue = {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (key: DictKey) => string;
};

const I18nContext = createContext<I18nContextValue | null>(null);

const STORAGE_KEY = "aionis-lang";

// Round 201: the English table is a dynamic import — the every-route chunk
// carries the (SSR-default) Chinese table only. First switch/download has a
// brief zh-rendered moment; the chunk is browser-cached afterwards.
let enPromise: Promise<typeof import("./dict-en")> | null = null;
function loadEn() {
  enPromise ??= import("./dict-en");
  return enPromise;
}

// Persisted-language mini-store (module cache + listeners + localStorage, the
// same pattern as lib/watchlist.ts). The provider reads the saved language via
// useSyncExternalStore instead of setState-in-effect: the server snapshot is
// always "zh" so the prerendered HTML stays deterministic, while the client
// hydrates to the stored value on mount — identical observable behavior to the
// previous mount-effect version, without the cascading render.
const langListeners = new Set<() => void>();
let cachedLang: Lang | null = null;

function readLang(): Lang {
  if (cachedLang === null) {
    let saved: string | null = null;
    try {
      saved = window.localStorage.getItem(STORAGE_KEY);
    } catch {
      // storage unavailable — fall through to the default below
    }
    cachedLang = saved === "en" ? "en" : "zh";
  }
  return cachedLang;
}

function getServerLang(): Lang {
  return "zh";
}

function subscribeLang(onStoreChange: () => void) {
  langListeners.add(onStoreChange);
  return () => {
    langListeners.delete(onStoreChange);
  };
}

function setStoredLang(next: Lang) {
  cachedLang = next;
  try {
    localStorage.setItem(STORAGE_KEY, next);
  } catch {
    // storage full / private mode — in-memory only, silently degrade
  }
  for (const cb of langListeners) cb();
}

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const lang = useSyncExternalStore(subscribeLang, readLang, getServerLang);
  const [table, setTable] = useState<Record<DictKey, string>>(zh);

  useEffect(() => {
    // Preload the English dictionary once the (stored) language resolves to
    // "en"; the async .then callback is where the setState lives.
    if (lang === "en") {
      void loadEn().then((m) => {
        setTable(m.en);
      });
    }
  }, [lang]);

  const setLang = (next: Lang) => {
    setStoredLang(next);
    if (next === "en") {
      void loadEn().then((m) => setTable(m.en));
    } else {
      setTable(zh);
    }
  };

  const t = (key: DictKey) => table[key] ?? key;

  return (
    <I18nContext.Provider value={{ lang, setLang, t }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) {
    throw new Error("useI18n must be used within I18nProvider");
  }
  return ctx;
}
