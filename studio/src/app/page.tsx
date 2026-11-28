import { TopBar } from "@/components/ui/TopBar";
import { ProductionHome } from "@/components/production/ProductionHome";

export default function Home() {
  return (
    <div className="flex h-full flex-col">
      <TopBar title="Production" />
      <main className="scroll-thin flex-1 overflow-auto p-6">
        <ProductionHome />
      </main>
    </div>
  );
}
