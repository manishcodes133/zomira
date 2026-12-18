import { useMutation, useQueryClient } from '@tanstack/react-query'
import { currentUserQueryKey } from '@/features/auth/useAuth'
import { updateMyProfile } from '@/services/userService'
import type { UpdateProfileInput } from '@/types/auth'

export function useUpdateProfile() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: UpdateProfileInput) => updateMyProfile(input),
    onSuccess: (user) => {
      queryClient.setQueryData(currentUserQueryKey, user)
    },
  })
}
