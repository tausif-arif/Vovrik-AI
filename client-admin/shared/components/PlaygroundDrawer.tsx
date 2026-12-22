import Playground from "../../features/dashboard/components/Playground";

export function PlaygroundDrawer({
  isOpen,
  onClose,
}: {
  isOpen: boolean;
  onClose: () => void;
}) {
  return <Playground isOpen={isOpen} onClose={onClose} />;
}
