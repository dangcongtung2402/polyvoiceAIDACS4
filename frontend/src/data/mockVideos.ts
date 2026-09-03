import type { VideoItem } from '../types/video';

export const MOCK_VIDEOS: VideoItem[] = [
  {
    id: 'demo-video',
    title: 'Khám phá Phố cổ Hội An',
    description: 'Hành trình trải nghiệm vẻ đẹp lung linh của Phố cổ Hội An về đêm với những con phố đèn lồng cổ rực và dòng sông Hoài thơ mộng.',
    thumbnail: 'https://images.unsplash.com/photo-1555939594-58d7cb561ad1?auto=format&fit=crop&w=1200&q=80',
    videoUrl: 'https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4',
    duration: '04:15',
    fileSize: '148 MB',
    createdAt: '2026-09-01',
    locationTag: 'Hội An, Quảng Nam',
    originalLanguage: {
      code: 'vi',
      name: 'Tiếng Việt',
      flag: 'VN',
    },
    targetLanguages: ['US', 'JP', 'FR'],
    status: 'completed',
    progressPercentage: 100,
    languageTracks: [
      { code: 'vi', name: 'Tiếng Việt', flag: '🇻🇳', status: 'original' },
      { code: 'en', name: 'English', flag: '🇺🇸', status: 'ready' },
      { code: 'ja', name: 'Japanese', flag: '🇯🇵', status: 'ready' },
      { code: 'fr', name: 'French', flag: '🇫🇷', status: 'ready' },
    ],
    subtitles: {
      vi: [
        { startTime: 0, endTime: 3, text: 'Chào mừng bạn đến với Phố cổ Hội An.' },
        { startTime: 3, endTime: 7, text: 'Nơi đây nổi tiếng với kiến trúc di sản văn hóa thế giới UNESCO và những con phố rợp bóng đèn lồng.' },
        { startTime: 7, endTime: 11, text: 'Dòng sông Hoài dịu êm mang theo những chiếc hoa đăng mang lời ước nguyện hạnh phúc.' },
        { startTime: 11, endTime: 15, text: 'Ẩm thực Hội An với Cao Lầu, Mì Quảng và Bánh Mì sẽ khiến du khách nhớ mãi không quên.' }
      ],
      en: [
        { startTime: 0, endTime: 3, text: 'Welcome to Hoi An Ancient Town.' },
        { startTime: 3, endTime: 7, text: 'It is famous for its UNESCO World Heritage architecture and vibrant lantern-lit streets.' },
        { startTime: 7, endTime: 11, text: 'The gentle Hoai River flows carrying flower lanterns with wishes for happiness.' },
        { startTime: 11, endTime: 15, text: 'Hoi An gastronomy with Cao Lau and Mi Quang will create unforgettable memories.' }
      ],
      ja: [
        { startTime: 0, endTime: 3, text: 'ホイアンの古い街へようこそ。' },
        { startTime: 3, endTime: 7, text: 'ユネスコ世界文化遺産の建築とランタンが輝く街並みで有名です。' },
        { startTime: 7, endTime: 11, text: '穏やかなホアイ川が幸福の願いを込めた灯籠を運んでいきます。' },
        { startTime: 11, endTime: 15, text: 'カオラウやミークアンなどのホイアングルメは忘れられない思い出となるでしょう。' }
      ],
      fr: [
        { startTime: 0, endTime: 3, text: 'Bienvenue dans la vieille ville de Hoi An.' },
        { startTime: 3, endTime: 7, text: 'Elle est célèbre pour son architecture inscrite au patrimoine mondial de l\'UNESCO.' },
        { startTime: 7, endTime: 11, text: 'La douce rivière Hoai emporte des lanternes d\'eau remplies de vœux.' },
        { startTime: 11, endTime: 15, text: 'La gastronomie de Hoi An vous laissera des souvenirs inoubliables.' }
      ]
    }
  },
  {
    id: 'hue-citadel',
    title: 'Khám phá Cố đô Huế',
    description: 'Chiêm ngưỡng sự cổ kính, uy nghiêm của Đại Nội Huế và nét thanh lịch của văn hóa cố đô bên bờ sông Hương.',
    thumbnail: 'https://images.unsplash.com/photo-1583417319070-4a69db38a482?auto=format&fit=crop&w=1200&q=80',
    videoUrl: 'https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ElephantsDream.mp4',
    duration: '06:30',
    fileSize: '210 MB',
    createdAt: '2026-09-01',
    locationTag: 'Cố đô Huế, Thừa Thiên Huế',
    originalLanguage: {
      code: 'vi',
      name: 'Tiếng Việt',
      flag: 'VN',
    },
    targetLanguages: ['US', 'DE'],
    status: 'processing',
    progressPercentage: 68,
    currentStepMessage: 'AI đang tạo giọng thuyết minh Japanese...',
    languageTracks: [
      { code: 'vi', name: 'Tiếng Việt', flag: '🇻🇳', status: 'original' },
      { code: 'en', name: 'English', flag: '🇺🇸', status: 'ready' },
      { code: 'de', name: 'German', flag: '🇩🇪', status: 'processing' },
    ],
    subtitles: {
      vi: [
        { startTime: 0, endTime: 4, text: 'Cố đô Huế - Vùng đất di sản đong đầy ký ức lịch sử Việt Nam.' },
        { startTime: 4, endTime: 8, text: 'Kinh thành Huế uy nghiêm rạng rỡ dưới ánh nắng ban mai.' }
      ],
      en: [
        { startTime: 0, endTime: 4, text: 'Hue Imperial Citadel - A land of heritage filled with historical memories.' },
        { startTime: 4, endTime: 8, text: 'The majestic Hue Citadel shines bright in the morning sun.' }
      ]
    }
  },
  {
    id: 'ha-long-bay',
    title: 'Vịnh Hạ Long - Kỳ quan thiên nhiên',
    description: 'Du thuyền rẽ sóng qua hàng ngàn hòn đảo đá vôi kỳ vĩ và những hang động huyền bí giữa làn nước xanh ngọc bích.',
    thumbnail: 'https://images.unsplash.com/photo-1528127269322-539801943592?auto=format&fit=crop&w=1200&q=80',
    videoUrl: 'https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerEscapes.mp4',
    duration: '03:45',
    fileSize: '132 MB',
    createdAt: '2026-08-30',
    locationTag: 'Vịnh Hạ Long, Quảng Ninh',
    originalLanguage: {
      code: 'vi',
      name: 'Tiếng Việt',
      flag: 'VN',
    },
    targetLanguages: ['US', 'JP'],
    status: 'completed',
    progressPercentage: 100,
    languageTracks: [
      { code: 'vi', name: 'Tiếng Việt', flag: '🇻🇳', status: 'original' },
      { code: 'en', name: 'English', flag: '🇺🇸', status: 'ready' },
      { code: 'ja', name: 'Japanese', flag: '🇯🇵', status: 'ready' },
    ],
    subtitles: {
      vi: [
        { startTime: 0, endTime: 4, text: 'Vịnh Hạ Long được UNESCO hai lần công nhận là Di sản Thiên nhiên Thế giới.' },
        { startTime: 4, endTime: 8, text: 'Khám phá bức tranh thủy mặc kỳ vĩ của thiên nhiên Việt Nam.' }
      ],
      en: [
        { startTime: 0, endTime: 4, text: 'Ha Long Bay has been twice recognized by UNESCO as a World Natural Heritage.' },
        { startTime: 4, endTime: 8, text: 'Explore the majestic landscape painting of Vietnam\'s nature.' }
      ]
    }
  },
  {
    id: 'ba-na-hills',
    title: 'Bà Nà Hills - Chốn bồng lai tiên cảnh',
    description: 'Khám phá vẻ đẹp ngoạn mục của Bà Nà với Cầu Vàng, Làng Pháp và không khí sẻ lạnh quanh năm.',
    thumbnail: 'https://images.unsplash.com/photo-1559592413-7cec4d0cae2b?auto=format&fit=crop&w=1200&q=80',
    videoUrl: 'https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerFun.mp4',
    duration: '05:20',
    fileSize: '180 MB',
    createdAt: '2026-08-28',
    locationTag: 'Bà Nà Hills, Đà Nẵng',
    originalLanguage: {
      code: 'vi',
      name: 'Tiếng Việt',
      flag: 'VN',
    },
    targetLanguages: ['KR', 'CN', 'TH'],
    status: 'completed',
    progressPercentage: 100,
    languageTracks: [
      { code: 'vi', name: 'Tiếng Việt', flag: '🇻🇳', status: 'original' },
      { code: 'kr', name: 'Korean', flag: '🇰🇷', status: 'ready' },
      { code: 'cn', name: 'Chinese', flag: '🇨🇳', status: 'ready' },
      { code: 'th', name: 'Thai', flag: '🇹🇭', status: 'ready' },
    ],
    subtitles: {
      vi: [
        { startTime: 0, endTime: 4, text: 'Bà Nà Hills - Mảnh đất du lịch tuyệt đẹp và đáng sống hàng đầu Việt Nam.' }
      ],
      en: [
        { startTime: 0, endTime: 4, text: 'Ba Na Hills - The most dynamic tourism destination in Vietnam.' }
      ]
    }
  }
];
