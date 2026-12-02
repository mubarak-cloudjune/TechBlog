import { apiClient } from './apiClient';
import type {
  AdminCategory,
  AdminOverview,
  AdminTag,
  AdminUserPage,
} from '@/types';

/**
 * Read-only editorial administration, plus the taxonomy writes that already
 * exist behind `editor`/`admin` role checks on the backend.
 *
 * There is intentionally no client-side role management: the server is the only
 * authority for permissions, and administrator creation stays in the CLI.
 */
export const adminService = {
  async getOverview(): Promise<AdminOverview> {
    const { data } = await apiClient.get<AdminOverview>('/admin/overview');
    return data;
  },

  async listUsers(params: { page?: number; pageSize?: number; role?: string } = {}): Promise<AdminUserPage> {
    const { data } = await apiClient.get<AdminUserPage>('/admin/users', {
      params: {
        page: params.page ?? 1,
        pageSize: params.pageSize ?? 20,
        ...(params.role ? { role: params.role } : {}),
      },
    });
    return data;
  },

  async listCategories(): Promise<AdminCategory[]> {
    const { data } = await apiClient.get<{ items: AdminCategory[] }>('/categories');
    return data.items;
  },

  async createCategory(name: string): Promise<AdminCategory> {
    const { data } = await apiClient.post<AdminCategory>('/categories', { name });
    return data;
  },

  async deleteCategory(categoryId: string): Promise<void> {
    await apiClient.delete(`/categories/${categoryId}`);
  },

  async listTags(): Promise<AdminTag[]> {
    const { data } = await apiClient.get<{ items: AdminTag[] }>('/tags');
    return data.items;
  },

  async createTag(name: string): Promise<AdminTag> {
    const { data } = await apiClient.post<AdminTag>('/tags', { name });
    return data;
  },

  async deleteTag(tagId: string): Promise<void> {
    await apiClient.delete(`/tags/${tagId}`);
  },
};
