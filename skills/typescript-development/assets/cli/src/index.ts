/** @file Public API of the word-stats library. */

export { AppError, InputError, UsageError } from "./shared/errors.ts";
export {
  FileTextSource,
  StatsService,
  type TextSource,
  type TextStats,
} from "./stats/index.ts";
