import type { Models } from "@rematch/core";

import { voice } from "@/store/models/voice";

export interface RootModel extends Models<RootModel> {
  voice: typeof voice;
}

export const models: RootModel = { voice };
