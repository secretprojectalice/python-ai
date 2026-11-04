import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createBrowserRouter, type RouteObject, RouterProvider } from "react-router";
import { AppLayout } from "@/layout/AppLayout";
import { Home } from "@/pages/Home";
import { LessonPage } from "@/pages/LessonPage";
import { Onboarding } from "@/pages/Onboarding";
import { Profile } from "@/pages/Profile";

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

export const routes: RouteObject[] = [
  { path: "/welcome", element: <Onboarding /> },
  {
    element: <AppLayout />,
    children: [
      { path: "/", element: <Home /> },
      { path: "/lessons/:lessonId", element: <LessonPage /> },
      { path: "/profile", element: <Profile /> },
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
