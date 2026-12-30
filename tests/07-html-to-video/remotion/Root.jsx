import React from "react";
import { Composition } from "remotion";
import { BenchComp } from "./BenchComp";

export const RemotionRoot = () => (
  <Composition
    id="main"
    component={BenchComp}
    durationInFrames={300}
    fps={30}
    width={1920}
    height={1080}
  />
);
