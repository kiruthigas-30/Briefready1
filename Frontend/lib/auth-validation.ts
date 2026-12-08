import { z } from "zod";

export const ROLE_OPTIONS = [
  "Freelancer",
  "Client",
] as const;

export type UserRole = (typeof ROLE_OPTIONS)[number];

export function isUserRole(value: string): value is UserRole {
  return (ROLE_OPTIONS as readonly string[]).includes(value);
}

export function isFreelancerRole(role: string): boolean {
  return role === "Freelancer" || role === "Project Manager" || role === "Development Team";
}

export function isClientRole(role: string): boolean {
  return role === "Client" || role === "Client / Reviewer";
}

export function getDashboardPathForRole(role: string): "/freelancer/dashboard" | "/client/dashboard" {
  return isClientRole(role) ? "/client/dashboard" : "/freelancer/dashboard";
}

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
  expectedRole: z.enum(ROLE_OPTIONS).optional(),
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
export type LoginApiValues = LoginValues & { expectedRole?: UserRole };
export type RegisterValues = z.infer<typeof registerSchema>;

export type SafeUser = {
  id: string;
  fullName: string;
  email: string;
  workspaceName: string;
  role: UserRole;
  emailVerified?: boolean;
  createdAt: string;
};

export const forgotPasswordSchema = z.object({
  email: z
    .string()
    .trim()
    .min(1, "Enter your email address.")
    .email("Enter a valid email address."),
});

export const resetPasswordSchema = z
  .object({
    newPassword: z
      .string()
      .min(8, "Use at least 8 characters.")
      .max(128, "Password is too long."),
    confirmPassword: z.string().min(1, "Confirm your new password."),
  })
  .refine((data) => data.newPassword === data.confirmPassword, {
    path: ["confirmPassword"],
    message: "Passwords don't match.",
  });

export type ForgotPasswordValues = z.infer<typeof forgotPasswordSchema>;
export type ResetPasswordValues = z.infer<typeof resetPasswordSchema>;
