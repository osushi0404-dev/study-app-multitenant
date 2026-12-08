"""
問題まわりの読み取りの組み立て（I587: 画像の配信）
"""
from typing import Optional

from django.db.models import QuerySet

from problems.models import MediaAsset, MediaAssetContent
from problems.querysets import learning_org_id


def visible_media_assets(user) -> QuerySet[MediaAsset]:
    """
    利用者に見せてよい画像（利用者が読む組織の、消されていない画像）

    組織は request.user から決める（規約 §5）。画像の組織と科目の組織の両方が、利用者が読む組織
    （learning_org_id。本人ひとりの組織の利用者は「公式」の組織・I665）であること。
    organization か subject が null の行は持ち主が分からないので返さない（I587・AC11）。
    中身は読まない（304 の判定に使うメタデータだけ）。
    """
    org_id = learning_org_id(user)
    if org_id is None:
        return MediaAsset.objects.none()
    return (
        MediaAsset.objects
        .filter(
            is_deleted=False,
            organization_id=org_id,
            subject__organization_id=org_id,
        )
        .only('id', 'mime_type', 'checksum_sha256')
    )


def media_asset_data(asset: MediaAsset) -> Optional[bytes]:
    """画像の中身のバイト列。中身の行が無ければ None"""
    data = (
        MediaAssetContent.objects
        .filter(asset_id=asset.id)
        .values_list('data', flat=True)
        .first()
    )
    return None if data is None else bytes(data)
