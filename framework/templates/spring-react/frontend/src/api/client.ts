import createClient from 'openapi-fetch'
import type { paths } from './schema'

/** Typed API client generated from contracts/openapi.yaml (npm run generate:api). */
export const api = createClient<paths>({ baseUrl: '' })

export type FieldError = { field: string; message: string }

/** Turns a problem+json body into a field → message map for forms. */
export function fieldErrors(problem: unknown): Record<string, string> {
  const errors = (problem as { errors?: FieldError[] } | undefined)?.errors ?? []
  return Object.fromEntries(errors.map(e => [e.field, e.message]))
}
