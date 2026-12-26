/** @file Public surface of the stats feature: the only module other features import. */

export { FileTextSource } from "./adapters/file-text-source.ts";
export type { TextStats } from "./core/models.ts";
export type { TextSource } from "./core/ports.ts";
export { StatsService } from "./core/stats-service.ts";
