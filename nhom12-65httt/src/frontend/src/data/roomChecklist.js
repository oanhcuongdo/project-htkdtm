
export const CHECKLIST_GROUPS = [
  {
    id: 'room_quality',
    title: 'Chất lượng phòng trọ',
    items: [
      {
        id: 'walls',
        label: 'Kiểm tra tường, trần, nền và độ ẩm',
        description:
          'Quan sát vết nứt, thấm nước, nấm mốc và tình trạng nền nhà.'
      },
      {
        id: 'ventilation',
        label: 'Kiểm tra cửa ra vào, cửa sổ và thông gió',
        description:
          'Đánh giá ánh sáng, khả năng thông thoáng và tình trạng cửa.'
      },
      {
        id: 'electricity',
        label: 'Kiểm tra hệ thống điện và ổ cắm',
        description:
          'Quan sát tình trạng công tắc, ổ cắm và thiết bị điện.'
      },
      {
        id: 'water',
        label: 'Kiểm tra nguồn nước và nhà vệ sinh',
        description:
          'Kiểm tra áp lực nước, khả năng thoát nước và vệ sinh.'
      }
    ]
  },
  {
    id: 'amenities_environment',
    title: 'Tiện nghi và môi trường',
    items: [
      {
        id: 'equipment',
        label: 'Kiểm tra thiết bị và tiện nghi được cung cấp',
        description:
          'Đối chiếu điều hòa, nóng lạnh, giường, tủ và các thiết bị với tin đăng.'
      },
      {
        id: 'parking',
        label: 'Kiểm tra chỗ để xe',
        description:
          'Xác nhận vị trí, sức chứa và điều kiện gửi xe.'
      },
      {
        id: 'environment',
        label: 'Kiểm tra tiếng ồn và môi trường xung quanh',
        description:
          'Đánh giá vệ sinh, tiếng ồn và môi trường sinh hoạt.'
      },
      {
        id: 'transport',
        label: 'Kiểm tra đường đi đến trường hoặc nơi làm việc',
        description:
          'Đánh giá khoảng cách và khả năng di chuyển thực tế.'
      }
    ]
  },
  {
    id: 'rental_cost',
    title: 'Chi phí thuê phòng',
    items: [
      {
        id: 'rent',
        label: 'Xác nhận giá thuê hàng tháng',
        description:
          'Kiểm tra giá thuê, kỳ thanh toán và điều kiện tăng giá.'
      },
      {
        id: 'utility_cost',
        label: 'Xác nhận đơn giá và cách tính điện nước',
        description:
          'Làm rõ đơn giá điện, nước và phương thức thanh toán.'
      },
      {
        id: 'additional_fees',
        label: 'Xác nhận phí dịch vụ và phí phát sinh',
        description:
          'Kiểm tra phí Internet, gửi xe, vệ sinh và các khoản khác.'
      },
      {
        id: 'deposit',
        label: 'Xác nhận tiền cọc và điều kiện hoàn cọc',
        description:
          'Làm rõ số tiền đặt cọc, trường hợp mất cọc và thời điểm hoàn cọc.'
      }
    ]
  },
  {
    id: 'security_contract',
    title: 'An ninh và hợp đồng',
    items: [
      {
        id: 'security',
        label: 'Kiểm tra khóa cửa và an ninh khu vực',
        description:
          'Kiểm tra khóa cửa, camera và việc kiểm soát người ra vào.'
      },
      {
        id: 'fire_safety',
        label: 'Kiểm tra lối thoát hiểm và phòng cháy',
        description:
          'Quan sát lối thoát hiểm, thiết bị báo cháy và bình chữa cháy.'
      },
      {
        id: 'landlord',
        label: 'Xác minh người cho thuê',
        description:
          'Kiểm tra danh tính và quyền cho thuê của người đăng tin.'
      },
      {
        id: 'contract',
        label: 'Đọc hợp đồng và các điều khoản thuê',
        description:
          'Kiểm tra thời hạn thuê, trách nhiệm các bên và điều kiện chấm dứt hợp đồng.'
      }
    ]
  }
];

export const CHECKLIST_ITEMS = CHECKLIST_GROUPS.flatMap(
  group => group.items
);

export const CHECKLIST_TOTAL = CHECKLIST_ITEMS.length;
