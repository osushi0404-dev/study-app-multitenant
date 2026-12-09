/**
 * APIレスポンス処理のユーティリティ関数
 * 型安全で堅牢なAPIレスポンス処理を提供
 */
export class ApiResponseUtils {
  /**
   * APIレスポンスのエラーハンドリング
   * @param error エラーオブジェクト
   * @param context エラーが発生したコンテキスト
   * @returns ユーザー向けのエラーメッセージ
   */
  static handleApiError(error: any, context: string = 'API'): string {
    console.error(`${context}エラー:`, error);

    // ネットワークエラー
    if (error.code === 'NETWORK_ERROR' || !error.response) {
      return 'ネットワークエラーが発生しました。インターネット接続を確認してください。';
    }

    // HTTPステータスコード別のメッセージ
    const status = error.response?.status;
    switch (status) {
      case 400:
        return 'リクエストに問題があります。入力内容を確認してください。';
      case 401:
        return '認証が必要です。ログインしてください。';
      case 403:
        return 'この操作を実行する権限がありません。';
      case 404:
        return '要求されたリソースが見つかりません。';
      case 422:
        return '入力データに問題があります。内容を確認してください。';
      case 500:
        return 'サーバーでエラーが発生しました。しばらく待ってから再試行してください。';
      case 503:
        return 'サービスが一時的に利用できません。しばらく待ってから再試行してください。';
      default:
        return 'エラーが発生しました。しばらく待ってから再試行してください。';
    }
  }
}

export default ApiResponseUtils;
