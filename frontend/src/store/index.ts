import {
  init,
  type RematchDispatch,
  type RematchRootState,
} from "@rematch/core";

import { models, type RootModel } from "@/store/models";

export function makeStore() {
  return init({ models });
}

export type AppStore = ReturnType<typeof makeStore>;
export type AppDispatch = RematchDispatch<RootModel>;
export type RootState = RematchRootState<RootModel>;
