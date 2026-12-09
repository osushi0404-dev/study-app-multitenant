/**
 * 組織の欄（/signup と設定の「組織の情報」で同じ・I666・I678）
 * 種類の値は API の OrganizationTypeEnum（裏側の ORGANIZATION_TYPE_CHOICES）、組織名の上限は Organization.name の max_length
 */
import * as yup from 'yup';
import type { OrganizationType } from '../types/api';

export const ORGANIZATION_TYPES: ReadonlyArray<{ value: OrganizationType; label: string }> = [
  { value: 'school', label: '学校' },
  { value: 'corporate', label: '企業' },
];

export const ORGANIZATION_NAME_MAX_LENGTH = 100;

/** 組織名・種類・カテゴリーの検証（文はサーバーの検証の文と同じ） */
export const organizationFieldRules = {
  name: yup
    .string()
    .trim()
    .required('組織名を入力してください')
    .max(ORGANIZATION_NAME_MAX_LENGTH, `組織名は${ORGANIZATION_NAME_MAX_LENGTH}文字以内で入力してください`),
  type: yup.string().required('組織の種類を選んでください'),
  categoryId: yup.string().required('カテゴリーを選んでください'),
};
