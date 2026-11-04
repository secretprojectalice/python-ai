import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createBrowserRouter, type RouteObject, RouterProvider } from "react-router";
import { RouteError } from "@/components/RouteError";
import { AppLayout } from "@/layout/AppLayout";
import { Home } from "@/pages/Home";
import { LessonPage } from "@/pages/LessonPage";
import { Onboarding } from "@/pages/Onboarding";
import { Profile } from "@/pages/Profile";

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

export const routes: RouteObject[] = [
  { path: "/welcome", element: <Onboarding />, errorElement: <RouteError /> },
  {
    element: <AppLayout />,
    errorElement: <RouteError />,
    children: [
      { path: "/", element: <Home /> },
      { path: "/lessons/:lessonId", element: <LessonPage /> },
      { path: "/profile", element: <Profile /> },
      {
        // Lazy: Monaco is large, so it loads only when an exercise is opened.
        path: "/exercises/:exerciseId",
        lazy: async () => ({ Component: (await import("@/pages/ExercisePage")).ExercisePage }),
      },
    ],
  },
];

const router = createBrowserRouter(routes);

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  );
}
