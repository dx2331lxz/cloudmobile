$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/generic_system.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/handheld_system_ext.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/aosp_product.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/handheld_vendor.mk)

# The generic vendor and platform come from the same pinned AOSP tree.
# There is no guest boot image whose patch level we could declare.
VENDOR_SECURITY_PATCH = $(PLATFORM_SECURITY_PATCH)

PRODUCT_NAME := cloudmobile_x86_64
PRODUCT_DEVICE := cloudmobile_x86_64
PRODUCT_BRAND := CloudMobile
PRODUCT_MODEL := CloudMobile Container 17
PRODUCT_NO_BIONIC_PAGE_SIZE_MACRO := true
