import { create } from "zustand";
import { persist } from "zustand/middleware";

export type View = "chat" | "models" | "documents" | "settings";

interface UiState {
  view: View;
  setView: (v: View) => void;

  sidebarOpen: boolean;
  inspectorOpen: boolean;
  toggleSidebar: () => void;
  toggleInspector: () => void;
  setSidebarOpen: (v: boolean) => void;
  setInspectorOpen: (v: boolean) => void;

  activeConversationId: string | null;
  setActiveConversation: (id: string | null) => void;

  // chat composition state
  temperature: number;
  setTemperature: (t: number) => void;
  ragEnabled: boolean;
  setRagEnabled: (v: boolean) => void;
  selectedDocumentIds: string[];
  toggleSelectedDocument: (id: string) => void;
  clearSelectedDocuments: () => void;
}

export const useUiStore = create<UiState>()(
  persist(
    (set) => ({
      view: "chat",
      setView: (view) => set({ view }),

      sidebarOpen: true,
      inspectorOpen: true,
      toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
      toggleInspector: () => set((s) => ({ inspectorOpen: !s.inspectorOpen })),
      setSidebarOpen: (sidebarOpen) => set({ sidebarOpen }),
      setInspectorOpen: (inspectorOpen) => set({ inspectorOpen }),

      activeConversationId: null,
      setActiveConversation: (activeConversationId) =>
        set({ activeConversationId }),

      temperature: 0.7,
      setTemperature: (temperature) => set({ temperature }),
      ragEnabled: false,
      setRagEnabled: (ragEnabled) => set({ ragEnabled }),
      selectedDocumentIds: [],
      toggleSelectedDocument: (id) =>
        set((s) => ({
          selectedDocumentIds: s.selectedDocumentIds.includes(id)
            ? s.selectedDocumentIds.filter((d) => d !== id)
            : [...s.selectedDocumentIds, id],
        })),
      clearSelectedDocuments: () => set({ selectedDocumentIds: [] }),
    }),
    {
      name: "lumen-ui",
      partialize: (s) => ({
        view: s.view,
        temperature: s.temperature,
        ragEnabled: s.ragEnabled,
      }),
    },
  ),
);
