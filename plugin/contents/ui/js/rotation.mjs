// Return null when no valid selection remains. Never fall back to unrelated
// library items after the user has chosen an explicit playlist.
export function nextItem(catalog, encoded, current, random = Math.random, allProjects = catalog) {
    let queue;
    try {
        queue = JSON.parse(encoded || "{}");
    } catch (_) {
        return null;
    }
    const available = new Map();
    for (const item of (queue?.ids?.length ? allProjects : catalog)) {
        if (item.file && ["video", "scene", "web"].includes(item.type)
            && !available.has(item.workshopid))
            available.set(item.workshopid, item);
    }
    if (!queue || typeof queue !== "object" || Array.isArray(queue)) return null;
    if ("ids" in queue && !Array.isArray(queue.ids)) return null;
    const ids = queue.ids?.length
        ? [...new Set(queue.ids)].filter(id => available.has(id))
        : [...available.keys()];
    if (!ids.length) return null;
    if (queue.ids?.length && queue.order === "sequence")
        return available.get(ids[(ids.indexOf(current) + 1) % ids.length]);
    const choices = ids.filter(id => id !== current);
    if (!choices.length) return available.get(ids[0]);
    return available.get(choices[Math.floor(random() * choices.length)]);
}
