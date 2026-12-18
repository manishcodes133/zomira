import { z } from 'zod'

// Mirrors backend validation in app/modules/auth/schemas.py and app/modules/users/schemas.py.
// The server is the authority; these rules give immediate feedback.

const email = z.string().trim().email('Enter a valid email address.').max(320)

export const loginSchema = z.object({
  email,
  password: z.string().min(1, 'Enter your password.').max(128),
})

export const registerSchema = z.object({
  full_name: z
    .string()
    .trim()
    .min(2, 'Enter your full name.')
    .max(120, 'Name must be 120 characters or fewer.'),
  email,
  password: z
    .string()
    .min(10, 'Use at least 10 characters.')
    .max(128, 'Use 128 characters or fewer.'),
})

export const profileSchema = z.object({
  full_name: z
    .string()
    .trim()
    .min(2, 'Enter your full name.')
    .max(120, 'Name must be 120 characters or fewer.'),
  phone: z
    .string()
    .trim()
    .refine((value) => value === '' || /^\+?[0-9]{10,15}$/.test(value), 'Enter a valid phone number, digits only.'),
})

export type LoginFormValues = z.infer<typeof loginSchema>
export type RegisterFormValues = z.infer<typeof registerSchema>
export type ProfileFormValues = z.infer<typeof profileSchema>
