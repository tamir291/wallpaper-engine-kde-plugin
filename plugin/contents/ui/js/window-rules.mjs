function normalize(value) {
    return String(value || "").trim().toLowerCase().replace(/\.desktop$/, "");
}

export function parseList(text) {
    return new Set(String(text || "").split(",").map(normalize).filter(Boolean));
}

export function action(id, name, pause, ignore) {
    const keys = [normalize(id), normalize(name)].filter(Boolean);
    if (keys.some(key => ignore.has(key))) return "ignore";
    if (keys.some(key => pause.has(key))) return "pause";
    return "default";
}
