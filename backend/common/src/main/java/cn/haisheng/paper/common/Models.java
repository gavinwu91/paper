package cn.haisheng.paper.common;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

public final class Models {
    public record GuideEntry(
        @NotNull @Pattern(regexp="product-[123]|story|cooperation") String slot,
        @NotNull @Size(max=70) String title, @NotNull @Size(max=1600) String body,
        @NotNull @Pattern(regexp="|toilet-roll|jumbo-roll|napkins|cocktail-napkins|facial-tissues|hand-towels|kitchen-towels") String category,
        @NotNull @Pattern(regexp="|/images/[a-zA-Z0-9_-]+[.](webp|jpg|jpeg|png)") @Size(max=200) String image,
        boolean published) {}
    private Models() {}
    public record Item(@NotBlank @Size(max=60) String product, @NotBlank @Size(max=100) String quantity,
                @NotNull @Size(max=200) String spec) {}

    public record Request(@NotNull UUID id, @NotBlank @Size(max=120) String company, @NotBlank @Size(max=160) String contact,
                   @Size(max=100) String scene, @Size(max=100) String district, @Size(max=500) String notes,
                   @Size(max=150) String source, @NotEmpty @Size(max=7) List<@NotNull @Valid Item> items) {}

    public record Follow(@NotBlank @Size(max=1000) String note, @Pattern(regexp="待联系|已联系|已报价|已成交|暂缓") @NotNull String status, LocalDate nextDate) {}

    public record Note(@NotBlank @Size(max=1000) String note) {}

    /** 线索跟进记录（lead_activity）。 */
    public record Activity(@NotNull @Pattern(regexp="电话|微信|拜访|短信|其他") String channel,
                    @NotNull @Pattern(regexp="未接通|有意向|无需求|要求勿扰|其他") String result,
                    @Size(max=1000) String note, LocalDate nextDate) {}

    public record Contact(@NotNull @Pattern(regexp="[0-9+() -]{0,40}") String phone,
                   @NotNull @Email @Size(max=160) String email) {}

}
