import type { Metadata } from "next";

import { LandingPage } from "@/components/landing/landing-page";

export const metadata: Metadata = {
  title: "Wayfold — A shorter way to everything.",
  description:
    "An intent-native web operating system that transforms human objectives into secure, executable workflows and adaptive application interfaces.",
  openGraph: {
    title: "Wayfold — A shorter way to everything.",
    description:
      "Express your goal. Let the web find the way. An intent-native web operating system converting human objectives into verified workflows.",
    type: "website",
    images: [
      {
        url: "/screenshots/overview-light.png",
        width: 1440,
        height: 900,
        alt: "Wayfold Operations OS overview",
      },
    ],
  },
};

export default function HomePage() {
  return <LandingPage />;
}
