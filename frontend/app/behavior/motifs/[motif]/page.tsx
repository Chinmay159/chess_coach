import {
  ADVANCED_MOTIF_ORDER,
  MOTIF_ORDER,
} from "@/lib/tacticalMotifs";
import MotifGamesClient from "./MotifGamesClient";

interface MotifGamesPageProps {
  params: Promise<{ motif: string }>;
}

export function generateStaticParams() {
  return [...MOTIF_ORDER, ...ADVANCED_MOTIF_ORDER].map((motif) => ({ motif }));
}

export default async function MotifGamesPage({ params }: MotifGamesPageProps) {
  const { motif } = await params;
  return <MotifGamesClient rawMotif={motif} />;
}
