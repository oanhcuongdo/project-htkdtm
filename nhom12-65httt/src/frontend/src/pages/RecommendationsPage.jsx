import { BrainCircuit, ShieldCheck, Sparkles, Wand2 } from 'lucide-react';
import { SmartRecommendationSection } from '../components/recommendation/SmartRecommendationSection';

const AI_PILLARS = [
  {
    icon: BrainCircuit,
    title: 'Học hành vi & Lịch sử',
    desc: 'Tổng hợp lượt xem, so sánh, wishlist và lịch sử tìm kiếm theo tài khoản (có suy giảm theo thời gian).',
  },
  {
    icon: Sparkles,
    title: 'Ngữ nghĩa pgvector 768d',
    desc: 'Đối chiếu embedding 768 chiều từ Google Gemini kết hợp bóc tách ngữ cảnh tiếng Việt tự do.',
  },
  {
    icon: ShieldCheck,
    title: 'Định giá hời & Độ an toàn',
    desc: 'Ưu tiên phòng rẻ hơn mặt bằng quận, thông tin đầy đủ, rủi ro tin ảo thấp và đa dạng chủ trọ.',
  },
];

export function RecommendationsPage() {
  return (
    <div className="space-y-6">
      <section className="rounded-3xl bg-gradient-to-r from-[#134E4A] via-[#0F766E] to-[#0369A1] p-6 text-white shadow-sm sm:p-8">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/15">
            <Wand2 className="h-6 w-6" />
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-teal-100">
              Hybrid AI · pgvector 768d
            </p>
            <h1 className="text-2xl font-bold sm:text-3xl">Gợi ý phòng thông minh</h1>
          </div>
        </div>
        <p className="mt-3 max-w-2xl text-sm text-teal-50">
          Hệ thống tự động kết hợp lịch sử tương tác, ngữ nghĩa mô tả phòng từ Gemini Embedding và phân tích định giá thị trường để đề xuất lựa chọn phù hợp nhất cho bạn.
        </p>

        <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
          {AI_PILLARS.map((pillar) => {
            const Icon = pillar.icon;
            return (
              <div key={pillar.title} className="rounded-2xl bg-white/10 p-3.5 backdrop-blur-xs">
                <div className="flex items-center gap-2 text-sm font-bold text-white">
                  <Icon className="h-4 w-4 text-teal-200" />
                  {pillar.title}
                </div>
                <p className="mt-1 text-xs leading-relaxed text-teal-50/90">{pillar.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      <SmartRecommendationSection limit={9} collapsible={false} showBreakdownByDefault />
    </div>
  );
}
