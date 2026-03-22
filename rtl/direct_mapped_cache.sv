`timescale 1ns / 1ps

module direct_mapped_cache #(
    parameter integer ADDR_W = sram_config_pkg::ADDR_WIDTH,
    parameter integer DATA_W = sram_config_pkg::DATA_WIDTH,
    parameter integer SRAM_ADDR_W = sram_config_pkg::SRAM_ADDR_WIDTH,
    parameter integer SRAM_NUM_WORDS = sram_config_pkg::SRAM_NUM_WORDS,
    parameter integer CACHE_LINES = sram_config_pkg::CACHE_NUM_LINES,
    parameter integer CACHE_INDEX_W = sram_config_pkg::CACHE_INDEX_BITS,
    parameter integer CACHE_TAG_W = sram_config_pkg::CACHE_TAG_WIDTH
) (
    input  wire                 clk,
    input  wire                 rst_n,
    input  wire                 req_valid,
    input  wire                 req_write,
    input  wire [ADDR_W-1:0]    addr,
    input  wire [DATA_W-1:0]    wdata,
    output wire                 ready,
    output reg                  resp_valid,
    output reg  [DATA_W-1:0]    rdata,

    output reg                  mem_req_valid,
    output reg                  mem_req_write,
    output reg  [ADDR_W-1:0]    mem_addr,
    output reg  [DATA_W-1:0]    mem_wdata,
    input  wire                 mem_ready,
    input  wire                 mem_resp_valid,
    input  wire [DATA_W-1:0]    mem_rdata,

    output reg  [31:0]          total_accesses,
    output reg  [31:0]          total_reads,
    output reg  [31:0]          total_writes,
    output reg  [31:0]          cache_hits,
    output reg  [31:0]          cache_misses,
    output reg  [31:0]          read_hits,
    output reg  [31:0]          write_hits,
    output reg  [31:0]          read_misses,
    output reg  [31:0]          write_misses,
    output reg  [63:0]          cycle_count,
    output reg  [63:0]          stall_cycle_count,

    output wire [31:0]          sram_read_count,
    output wire [31:0]          sram_write_count,
    output wire [31:0]          sram_idle_cycle_count,
    output wire [63:0]          sram_dynamic_read_energy_aj,
    output wire [63:0]          sram_dynamic_write_energy_aj,
    output wire [63:0]          sram_leakage_energy_aj,
    output wire [63:0]          sram_total_energy_aj
) ;

  localparam integer INDEX_W = (CACHE_INDEX_W > 0) ? CACHE_INDEX_W : 1;

  localparam [2:0] STATE_IDLE          = 3'd0;
  localparam [2:0] STATE_LOOKUP_WAIT   = 3'd1;
  localparam [2:0] STATE_WRITEBACK_WAIT= 3'd2;
  localparam [2:0] STATE_REFILL_WAIT   = 3'd3;
  localparam [2:0] STATE_INSTALL_WAIT  = 3'd4;

  reg [2:0]               state;
  reg [CACHE_TAG_W-1:0]   tag_array [0:CACHE_LINES-1];
  reg                     valid_array [0:CACHE_LINES-1];
  reg                     dirty_array [0:CACHE_LINES-1];
  integer                 line_idx;

  reg                     current_req_write;
  reg [ADDR_W-1:0]        current_req_addr;
  reg [DATA_W-1:0]        current_req_wdata;
  reg [INDEX_W-1:0]       current_index;
  reg [CACHE_TAG_W-1:0]   current_tag;

  reg                     install_is_read_response;
  reg                     install_mark_dirty;
  reg [DATA_W-1:0]        install_response_rdata;

  reg                     sram_req_valid;
  reg                     sram_req_write;
  reg [SRAM_ADDR_W-1:0]   sram_addr;
  reg [DATA_W-1:0]        sram_wdata;
  wire                    sram_ready;
  wire                    sram_busy;
  wire                    sram_resp_valid;
  wire [DATA_W-1:0]       sram_rdata;

  function [INDEX_W-1:0] cache_index;
    input [ADDR_W-1:0] full_addr;
    begin
      if (CACHE_INDEX_W == 0) begin
        cache_index = {INDEX_W{1'b0}};
      end else begin
        cache_index = full_addr[CACHE_INDEX_W-1:0];
      end
    end
  endfunction

  function [CACHE_TAG_W-1:0] cache_tag;
    input [ADDR_W-1:0] full_addr;
    begin
      if (CACHE_INDEX_W == 0) begin
        cache_tag = full_addr[CACHE_TAG_W-1:0];
      end else begin
        cache_tag = full_addr >> CACHE_INDEX_W;
      end
    end
  endfunction

  function [ADDR_W-1:0] compose_addr;
    input [CACHE_TAG_W-1:0] tag_value;
    input [INDEX_W-1:0] index_value;
    reg [ADDR_W-1:0] temp_addr;
    begin
      temp_addr = {ADDR_W{1'b0}};
      if (CACHE_INDEX_W == 0) begin
        temp_addr = tag_value;
      end else begin
        temp_addr = temp_addr | (tag_value << CACHE_INDEX_W);
        temp_addr = temp_addr | index_value[CACHE_INDEX_W-1:0];
      end
      compose_addr = temp_addr;
    end
  endfunction

  function [SRAM_ADDR_W-1:0] line_to_sram_addr;
    input [INDEX_W-1:0] index_value;
    reg [SRAM_ADDR_W-1:0] temp_addr;
    begin
      temp_addr = {SRAM_ADDR_W{1'b0}};
      if (CACHE_INDEX_W != 0) begin
        temp_addr = temp_addr | index_value[CACHE_INDEX_W-1:0];
      end
      line_to_sram_addr = temp_addr;
    end
  endfunction

  assign ready = (state == STATE_IDLE);

  sram16x4_model #(
      .ADDR_W(SRAM_ADDR_W),
      .DATA_W(DATA_W),
      .NUM_WORDS(SRAM_NUM_WORDS)
  ) data_array (
      .clk(clk),
      .rst_n(rst_n),
      .req_valid(sram_req_valid),
      .req_write(sram_req_write),
      .addr(sram_addr),
      .wdata(sram_wdata),
      .ready(sram_ready),
      .busy(sram_busy),
      .resp_valid(sram_resp_valid),
      .rdata(sram_rdata),
      .read_count(sram_read_count),
      .write_count(sram_write_count),
      .idle_cycle_count(sram_idle_cycle_count),
      .dynamic_read_energy_aj(sram_dynamic_read_energy_aj),
      .dynamic_write_energy_aj(sram_dynamic_write_energy_aj),
      .leakage_energy_aj(sram_leakage_energy_aj),
      .total_energy_aj(sram_total_energy_aj)
  );

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      resp_valid <= 1'b0;
      rdata <= {DATA_W{1'b0}};

      mem_req_valid <= 1'b0;
      mem_req_write <= 1'b0;
      mem_addr <= {ADDR_W{1'b0}};
      mem_wdata <= {DATA_W{1'b0}};

      sram_req_valid <= 1'b0;
      sram_req_write <= 1'b0;
      sram_addr <= {SRAM_ADDR_W{1'b0}};
      sram_wdata <= {DATA_W{1'b0}};

      state <= STATE_IDLE;

      current_req_write <= 1'b0;
      current_req_addr <= {ADDR_W{1'b0}};
      current_req_wdata <= {DATA_W{1'b0}};
      current_index <= {INDEX_W{1'b0}};
      current_tag <= {CACHE_TAG_W{1'b0}};

      install_is_read_response <= 1'b0;
      install_mark_dirty <= 1'b0;
      install_response_rdata <= {DATA_W{1'b0}};

      total_accesses <= 32'd0;
      total_reads <= 32'd0;
      total_writes <= 32'd0;
      cache_hits <= 32'd0;
      cache_misses <= 32'd0;
      read_hits <= 32'd0;
      write_hits <= 32'd0;
      read_misses <= 32'd0;
      write_misses <= 32'd0;
      cycle_count <= 64'd0;
      stall_cycle_count <= 64'd0;

      for (line_idx = 0; line_idx < CACHE_LINES; line_idx = line_idx + 1) begin
        tag_array[line_idx] <= {CACHE_TAG_W{1'b0}};
        valid_array[line_idx] <= 1'b0;
        dirty_array[line_idx] <= 1'b0;
      end
    end else begin
      resp_valid <= 1'b0;
      mem_req_valid <= 1'b0;
      sram_req_valid <= 1'b0;

      cycle_count <= cycle_count + 1'b1;
      if (state != STATE_IDLE) begin
        stall_cycle_count <= stall_cycle_count + 1'b1;
      end

      case (state)
        STATE_IDLE: begin
          if (req_valid) begin
            total_accesses <= total_accesses + 1'b1;
            if (req_write) begin
              total_writes <= total_writes + 1'b1;
            end else begin
              total_reads <= total_reads + 1'b1;
            end

            current_req_write <= req_write;
            current_req_addr <= addr;
            current_req_wdata <= wdata;
            current_index <= cache_index(addr);
            current_tag <= cache_tag(addr);

            sram_req_valid <= 1'b1;
            sram_req_write <= 1'b0;
            sram_addr <= line_to_sram_addr(cache_index(addr));
            sram_wdata <= {DATA_W{1'b0}};

            state <= STATE_LOOKUP_WAIT;
          end
        end

        STATE_LOOKUP_WAIT: begin
          if (sram_resp_valid) begin
            if (valid_array[current_index] && (tag_array[current_index] == current_tag)) begin
              cache_hits <= cache_hits + 1'b1;

              if (current_req_write) begin
                write_hits <= write_hits + 1'b1;
                install_is_read_response <= 1'b0;
                install_mark_dirty <= 1'b1;
                install_response_rdata <= current_req_wdata;

                dirty_array[current_index] <= 1'b1;
                sram_req_valid <= 1'b1;
                sram_req_write <= 1'b1;
                sram_addr <= line_to_sram_addr(current_index);
                sram_wdata <= current_req_wdata;

                state <= STATE_INSTALL_WAIT;
              end else begin
                read_hits <= read_hits + 1'b1;
                rdata <= sram_rdata;
                resp_valid <= 1'b1;
                state <= STATE_IDLE;
              end
            end else begin
              cache_misses <= cache_misses + 1'b1;

              if (current_req_write) begin
                write_misses <= write_misses + 1'b1;
              end else begin
                read_misses <= read_misses + 1'b1;
              end

              if (valid_array[current_index] && dirty_array[current_index]) begin
                mem_req_valid <= 1'b1;
                mem_req_write <= 1'b1;
                mem_addr <= compose_addr(tag_array[current_index], current_index);
                mem_wdata <= sram_rdata;
                state <= STATE_WRITEBACK_WAIT;
              end else if (current_req_write) begin
                tag_array[current_index] <= current_tag;
                valid_array[current_index] <= 1'b1;
                dirty_array[current_index] <= 1'b1;

                install_is_read_response <= 1'b0;
                install_mark_dirty <= 1'b1;
                install_response_rdata <= current_req_wdata;

                sram_req_valid <= 1'b1;
                sram_req_write <= 1'b1;
                sram_addr <= line_to_sram_addr(current_index);
                sram_wdata <= current_req_wdata;
                state <= STATE_INSTALL_WAIT;
              end else begin
                mem_req_valid <= 1'b1;
                mem_req_write <= 1'b0;
                mem_addr <= current_req_addr;
                mem_wdata <= {DATA_W{1'b0}};
                state <= STATE_REFILL_WAIT;
              end
            end
          end
        end

        STATE_WRITEBACK_WAIT: begin
          if (mem_resp_valid) begin
            if (current_req_write) begin
              tag_array[current_index] <= current_tag;
              valid_array[current_index] <= 1'b1;
              dirty_array[current_index] <= 1'b1;

              install_is_read_response <= 1'b0;
              install_mark_dirty <= 1'b1;
              install_response_rdata <= current_req_wdata;

              sram_req_valid <= 1'b1;
              sram_req_write <= 1'b1;
              sram_addr <= line_to_sram_addr(current_index);
              sram_wdata <= current_req_wdata;
              state <= STATE_INSTALL_WAIT;
            end else begin
              mem_req_valid <= 1'b1;
              mem_req_write <= 1'b0;
              mem_addr <= current_req_addr;
              mem_wdata <= {DATA_W{1'b0}};
              state <= STATE_REFILL_WAIT;
            end
          end
        end

        STATE_REFILL_WAIT: begin
          if (mem_resp_valid) begin
            tag_array[current_index] <= current_tag;
            valid_array[current_index] <= 1'b1;
            dirty_array[current_index] <= 1'b0;

            install_is_read_response <= 1'b1;
            install_mark_dirty <= 1'b0;
            install_response_rdata <= mem_rdata;

            sram_req_valid <= 1'b1;
            sram_req_write <= 1'b1;
            sram_addr <= line_to_sram_addr(current_index);
            sram_wdata <= mem_rdata;
            state <= STATE_INSTALL_WAIT;
          end
        end

        STATE_INSTALL_WAIT: begin
          if (sram_resp_valid) begin
            dirty_array[current_index] <= install_mark_dirty;
            rdata <= install_response_rdata;
            resp_valid <= 1'b1;
            state <= STATE_IDLE;
          end
        end

        default: begin
          state <= STATE_IDLE;
        end
      endcase
    end
  end

endmodule
