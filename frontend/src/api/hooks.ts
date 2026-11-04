import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Schemas, unwrap } from "./client";

export type Provider = Schemas["Provider"];

export function useProfile() {
  return useQuery({ queryKey: ["profile"], queryFn: async () => unwrap(await api.GET("/api/profile")) });
}

export function useModels() {
  return useQuery({
    queryKey: ["models"],
    queryFn: async () => unwrap(await api.GET("/api/models")),
    staleTime: Infinity,
  });
}

export function useModules() {
  return useQuery({ queryKey: ["modules"], queryFn: async () => unwrap(await api.GET("/api/modules")) });
}

export function useLesson(lessonId: string) {
  return useQuery({
    queryKey: ["lesson", lessonId],
    queryFn: async () =>
      unwrap(await api.GET("/api/lessons/{lesson_id}", { params: { path: { lesson_id: lessonId } } })),
  });
}

export function useQuiz(quizId: string | null | undefined) {
  return useQuery({
    queryKey: ["quiz", quizId],
    enabled: !!quizId,
    queryFn: async () =>
      unwrap(await api.GET("/api/quizzes/{quiz_id}", { params: { path: { quiz_id: quizId! } } })),
  });
}

export function useExercise(exerciseId: string) {
  return useQuery({
    queryKey: ["exercise", exerciseId],
    queryFn: async () =>
      unwrap(
        await api.GET("/api/exercises/{exercise_id}", {
          params: { path: { exercise_id: exerciseId } },
        }),
      ),
  });
}

/** Progress changes (status, spend) show up in several views: refresh them together. */
function useRefreshProgress() {
  const queryClient = useQueryClient();
  return () => {
    for (const key of ["profile", "modules", "lesson", "exercise"]) {
      void queryClient.invalidateQueries({ queryKey: [key] });
    }
  };
}

export function useUpdateProfile() {
  const queryClient = useQueryClient();
  const refresh = useRefreshProgress();
  return useMutation({
    mutationFn: async (body: Schemas["ProfileUpdate"]) => unwrap(await api.PATCH("/api/profile", { body })),
    onSuccess: (profile) => {
      // Update the cache synchronously: pages that read the profile right after (e.g. the
      // onboarding redirect) must not see the stale version while the refetch is in flight.
      queryClient.setQueryData(["profile"], profile);
      refresh();
    },
  });
}

export function useSaveKey() {
  const refresh = useRefreshProgress();
  return useMutation({
    mutationFn: async ({ provider, key }: { provider: Provider; key: string }) =>
      unwrap(await api.PUT("/api/profile/keys/{provider}", { params: { path: { provider } }, body: { key } })),
    onSuccess: refresh,
  });
}

export function useDeleteKey() {
  const refresh = useRefreshProgress();
  return useMutation({
    mutationFn: async (provider: Provider) =>
      unwrap(await api.DELETE("/api/profile/keys/{provider}", { params: { path: { provider } } })),
    onSuccess: refresh,
  });
}

export function useCompleteLesson() {
  const refresh = useRefreshProgress();
  return useMutation({
    mutationFn: async (lessonId: string) =>
      unwrap(
        await api.POST("/api/lessons/{lesson_id}/complete", { params: { path: { lesson_id: lessonId } } }),
      ),
    onSuccess: refresh,
  });
}

export function useAnswerQuiz(quizId: string) {
  const refresh = useRefreshProgress();
  return useMutation({
    mutationFn: async (body: Schemas["QuizAnswer"]) =>
      unwrap(await api.POST("/api/quizzes/{quiz_id}/answers", { params: { path: { quiz_id: quizId } }, body })),
    onSuccess: refresh,
  });
}

// ---------- Developer tools (backend: DEBUG_TOOLS) ----------
export function useResetProfile() {
  const refresh = useRefreshProgress();
  return useMutation({
    mutationFn: async (removeKeys: boolean) =>
      unwrap(await api.POST("/api/debug/reset-profile", { body: { removeKeys } })),
    onSuccess: refresh,
  });
}

export function useResetProgress() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: Schemas["ResetProgress"]) =>
      unwrap(await api.POST("/api/debug/reset-progress", { body })),
    onSuccess: () => queryClient.invalidateQueries(), // everything may have changed
  });
}

// ---------- Exercises ----------
const exerciseParams = (exerciseId: string) => ({ params: { path: { exercise_id: exerciseId } } });

export function useFiles(exerciseId: string) {
  return useQuery({
    queryKey: ["files", exerciseId],
    queryFn: async () => unwrap(await api.GET("/api/exercises/{exercise_id}/files", exerciseParams(exerciseId))),
    staleTime: Infinity, // the editor owns the files once loaded
  });
}

export async function saveFiles(exerciseId: string, files: Schemas["WorkspaceFile"][]) {
  unwrap(await api.PUT("/api/exercises/{exercise_id}/files", { ...exerciseParams(exerciseId), body: files }));
}

export function useUnlockHint(exerciseId: string) {
  const refresh = useRefreshProgress();
  return useMutation({
    mutationFn: async () => unwrap(await api.POST("/api/exercises/{exercise_id}/hints", exerciseParams(exerciseId))),
    onSuccess: refresh,
  });
}

export function useRevealSolution(exerciseId: string) {
  const refresh = useRefreshProgress();
  return useMutation({
    mutationFn: async (giveUp: boolean) =>
      unwrap(
        await api.POST("/api/exercises/{exercise_id}/solution", { ...exerciseParams(exerciseId), body: { giveUp } }),
      ),
    onSuccess: refresh,
  });
}

export function useResetWorkspace(exerciseId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => unwrap(await api.POST("/api/exercises/{exercise_id}/reset", exerciseParams(exerciseId))),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["files", exerciseId] }),
  });
}

export async function startRun(exerciseId: string, mode: Schemas["RunMode"]) {
  return unwrap(await api.POST("/api/exercises/{exercise_id}/runs", { ...exerciseParams(exerciseId), body: { mode } }));
}

export { useRefreshProgress };
