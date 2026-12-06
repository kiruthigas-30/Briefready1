import { z } from "zod";

export const ROLE_OPTIONS = [
  "Freelancer",
  "Project Manager",
  "Development Team",
  "Client / Reviewer",
] as const;

export type UserRole = (typeof ROLE_OPTIONS)[number];

export const loginSchema = z.object({
  email: z
    .string()
    .trim()
    .min(1, "Enter your email address.")
    .email("Enter a valid email address."),
  password: z.string().min(8, "Password must be at least 8 characters.").max(128, "Password is too long."),
  remember: z.boolean(),
});

export const loginApiSchema = loginSchema.extend({
  remember: z.boolean().optional().default(false),
});

export const registerSchema = z
  .object({
    fullName: z.string().trim().min(2, "Enter your full name.").max(100, "Full name is too long."),
    workEmail: z
      .string()
      .trim()
      .min(1, "Enter your work email.")
      .email("Enter a valid work email.")
      .max(254, "Email address is too long."),
    password: z.string().min(8, "Use at least 8 characters.").max(128, "Password is too long."),
    confirmPassword: z.string().min(1, "Confirm your password."),
    workspaceName: z.string().trim().min(2, "Name your workspace.").max(100, "Workspace name is too long."),
    role: z
      .string()
      .refine((value) => (ROLE_OPTIONS as readonly string[]).includes(value), "Choose the role that fits you best."),
    terms: z.boolean().refine((value) => value === true, "You need to accept the terms to continue."),
  })
  .refine((data) => data.password === data.confirmPassword, {
    path: ["confirmPassword"],
    message: "Passwords don't match.",
  });

export type LoginValues = z.infer<typeof loginSchema>;
export type RegisterValues = z.infer<typeof registerSchema>;

export type SafeUser = {
  id: string;
  fullName: string;
  email: string;
  workspaceName: string;
  role: UserRole;
  createdAt: string;
};
