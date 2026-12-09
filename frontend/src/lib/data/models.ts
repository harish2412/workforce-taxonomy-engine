import "server-only";
import { cache } from "react";
import { loadSnapshot } from "./server";
import { RelIndex } from "@/lib/relationships";
import { skillModel, taskModel } from "@/lib/taxonomy-view";

export const getRelIndex = cache(async () => new RelIndex(await loadSnapshot("relationships")));

export const getSkillModel = cache(async () => {
  const [s, t, p, st, w, rel] = await Promise.all([
    loadSnapshot("skills"),
    loadSnapshot("tasks"),
    loadSnapshot("postingsIndex"),
    loadSnapshot("skillStatements"),
    loadSnapshot("workforce"),
    getRelIndex(),
  ]);
  return skillModel(s, p, rel, new Map(t.topics.map((x) => [x.id, x.name])), st, w);
});

export const getTaskModel = cache(async () => {
  const [s, t, w, rel] = await Promise.all([loadSnapshot("skills"), loadSnapshot("tasks"), loadSnapshot("workforce"), getRelIndex()]);
  return taskModel(t, rel, new Map(s.topics.map((x) => [x.id, x.name])), w);
});
