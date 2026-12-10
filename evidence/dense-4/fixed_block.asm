
bench-fixed:     file format elf64-x86-64


Disassembly of section .init:

Disassembly of section .plt:

Disassembly of section .text:

000000000040d860 <dense4::fixed_block(dense3::Streams, dense3::Entry const*, unsigned long const*, unsigned int)>:
  40d860:	f3 0f 1e fa          	endbr64
  40d864:	55                   	push   rbp
  40d865:	48 89 e5             	mov    rbp,rsp
  40d868:	41 57                	push   r15
  40d86a:	49 89 ff             	mov    r15,rdi
  40d86d:	41 56                	push   r14
  40d86f:	49 be ab aa aa aa aa 	movabs r14,0xaaaaaaaaaaaaaaab
  40d876:	aa aa aa
  40d879:	41 55                	push   r13
  40d87b:	49 89 f5             	mov    r13,rsi
  40d87e:	41 54                	push   r12
  40d880:	53                   	push   rbx
  40d881:	89 d3                	mov    ebx,edx
  40d883:	48 83 e4 e0          	and    rsp,0xffffffffffffffe0
  40d887:	48 83 ec 40          	sub    rsp,0x40
  40d88b:	64 48 8b 04 25 28 00 	mov    rax,QWORD PTR fs:0x28
  40d892:	00 00
  40d894:	48 89 44 24 38       	mov    QWORD PTR [rsp+0x38],rax
  40d899:	31 c0                	xor    eax,eax
  40d89b:	eb 1c                	jmp    40d8b9 <dense4::fixed_block(dense3::Streams, dense3::Entry const*, unsigned long const*, unsigned int)+0x59>
  40d89d:	0f 1f 00             	nop    DWORD PTR [rax]
  40d8a0:	c5 f8 77             	vzeroupper
  40d8a3:	89 da                	mov    edx,ebx
  40d8a5:	4c 89 fe             	mov    rsi,r15
  40d8a8:	48 8d 7d 10          	lea    rdi,[rbp+0x10]
  40d8ac:	e8 1f e3 ff ff       	call   40bbd0 <dense3::checked(dense3::Streams&, dense3::Entry const*, unsigned int)>
  40d8b1:	84 c0                	test   al,al
  40d8b3:	0f 84 e7 00 00 00    	je     40d9a0 <dense4::fixed_block(dense3::Streams, dense3::Entry const*, unsigned long const*, unsigned int)+0x140>
  40d8b9:	48 8b 7d 10          	mov    rdi,QWORD PTR [rbp+0x10]
  40d8bd:	4c 8b 65 18          	mov    r12,QWORD PTR [rbp+0x18]
  40d8c1:	4c 39 e7             	cmp    rdi,r12
  40d8c4:	0f 83 cc 00 00 00    	jae    40d996 <dense4::fixed_block(dense3::Streams, dense3::Entry const*, unsigned long const*, unsigned int)+0x136>
  40d8ca:	48 8b 4d 50          	mov    rcx,QWORD PTR [rbp+0x50]
  40d8ce:	48 8b 55 60          	mov    rdx,QWORD PTR [rbp+0x60]
  40d8d2:	c4 e1 f9 6e df       	vmovq  xmm3,rdi
  40d8d7:	48 8b 75 38          	mov    rsi,QWORD PTR [rbp+0x38]
  40d8db:	48 2b 75 30          	sub    rsi,QWORD PTR [rbp+0x30]
  40d8df:	48 29 ca             	sub    rdx,rcx
  40d8e2:	48 c1 ee 03          	shr    rsi,0x3
  40d8e6:	c5 fa 7e 55 40       	vmovq  xmm2,QWORD PTR [rbp+0x40]
  40d8eb:	c4 e3 e1 22 45 30 01 	vpinsrq xmm0,xmm3,QWORD PTR [rbp+0x30],0x1
  40d8f2:	48 89 d0             	mov    rax,rdx
  40d8f5:	49 f7 e6             	mul    r14
  40d8f8:	48 8b 45 48          	mov    rax,QWORD PTR [rbp+0x48]
  40d8fc:	c4 e3 e9 22 c9 01    	vpinsrq xmm1,xmm2,rcx,0x1
  40d902:	c4 e3 7d 38 c1 01    	vinserti128 ymm0,ymm0,xmm1,0x1
  40d908:	48 c1 ea 07          	shr    rdx,0x7
  40d90c:	48 39 d6             	cmp    rsi,rdx
  40d90f:	48 0f 47 f2          	cmova  rsi,rdx
  40d913:	48 2b 45 40          	sub    rax,QWORD PTR [rbp+0x40]
  40d917:	48 c1 e8 06          	shr    rax,0x6
  40d91b:	48 39 c6             	cmp    rsi,rax
  40d91e:	48 0f 47 f0          	cmova  rsi,rax
  40d922:	4c 89 e0             	mov    rax,r12
  40d925:	48 29 f8             	sub    rax,rdi
  40d928:	48 c1 e8 03          	shr    rax,0x3
  40d92c:	48 39 c6             	cmp    rsi,rax
  40d92f:	48 0f 47 f0          	cmova  rsi,rax
  40d933:	48 85 f6             	test   rsi,rsi
  40d936:	0f 84 64 ff ff ff    	je     40d8a0 <dense4::fixed_block(dense3::Streams, dense3::Entry const*, unsigned long const*, unsigned int)+0x40>
  40d93c:	48 2b 4d 58          	sub    rcx,QWORD PTR [rbp+0x58]
  40d940:	8b 45 68             	mov    eax,DWORD PTR [rbp+0x68]
  40d943:	48 8d 34 f7          	lea    rsi,[rdi+rsi*8]
  40d947:	4c 89 ea             	mov    rdx,r13
  40d94a:	39 cb                	cmp    ebx,ecx
  40d94c:	48 89 e7             	mov    rdi,rsp
  40d94f:	c5 fd 7f 04 24       	vmovdqa YMMWORD PTR [rsp],ymm0
  40d954:	0f 46 cb             	cmovbe ecx,ebx
  40d957:	89 44 24 20          	mov    DWORD PTR [rsp+0x20],eax
  40d95b:	c5 f8 77             	vzeroupper
  40d95e:	e8 2d fc ff ff       	call   40d590 <dense4::fixed_hot(dense4::HotPointers&, unsigned char const*, unsigned long const*, unsigned int)>
  40d963:	48 8b 44 24 08       	mov    rax,QWORD PTR [rsp+0x8]
  40d968:	48 8b 3c 24          	mov    rdi,QWORD PTR [rsp]
  40d96c:	48 89 45 30          	mov    QWORD PTR [rbp+0x30],rax
  40d970:	48 8b 44 24 10       	mov    rax,QWORD PTR [rsp+0x10]
  40d975:	48 89 7d 10          	mov    QWORD PTR [rbp+0x10],rdi
  40d979:	48 89 45 40          	mov    QWORD PTR [rbp+0x40],rax
  40d97d:	48 8b 44 24 18       	mov    rax,QWORD PTR [rsp+0x18]
  40d982:	48 89 45 50          	mov    QWORD PTR [rbp+0x50],rax
  40d986:	8b 44 24 20          	mov    eax,DWORD PTR [rsp+0x20]
  40d98a:	89 45 68             	mov    DWORD PTR [rbp+0x68],eax
  40d98d:	4c 39 e7             	cmp    rdi,r12
  40d990:	0f 82 0d ff ff ff    	jb     40d8a3 <dense4::fixed_block(dense3::Streams, dense3::Entry const*, unsigned long const*, unsigned int)+0x43>
  40d996:	48 8b 45 28          	mov    rax,QWORD PTR [rbp+0x28]
  40d99a:	48 39 45 20          	cmp    QWORD PTR [rbp+0x20],rax
  40d99e:	74 21                	je     40d9c1 <dense4::fixed_block(dense3::Streams, dense3::Entry const*, unsigned long const*, unsigned int)+0x161>
  40d9a0:	31 c0                	xor    eax,eax
  40d9a2:	48 8b 54 24 38       	mov    rdx,QWORD PTR [rsp+0x38]
  40d9a7:	64 48 2b 14 25 28 00 	sub    rdx,QWORD PTR fs:0x28
  40d9ae:	00 00
  40d9b0:	75 34                	jne    40d9e6 <dense4::fixed_block(dense3::Streams, dense3::Entry const*, unsigned long const*, unsigned int)+0x186>
  40d9b2:	48 8d 65 d8          	lea    rsp,[rbp-0x28]
  40d9b6:	5b                   	pop    rbx
  40d9b7:	41 5c                	pop    r12
  40d9b9:	41 5d                	pop    r13
  40d9bb:	41 5e                	pop    r14
  40d9bd:	41 5f                	pop    r15
  40d9bf:	5d                   	pop    rbp
  40d9c0:	c3                   	ret
  40d9c1:	48 8b 45 38          	mov    rax,QWORD PTR [rbp+0x38]
  40d9c5:	48 39 45 30          	cmp    QWORD PTR [rbp+0x30],rax
  40d9c9:	75 d5                	jne    40d9a0 <dense4::fixed_block(dense3::Streams, dense3::Entry const*, unsigned long const*, unsigned int)+0x140>
  40d9cb:	48 8b 45 48          	mov    rax,QWORD PTR [rbp+0x48]
  40d9cf:	48 39 45 40          	cmp    QWORD PTR [rbp+0x40],rax
  40d9d3:	75 cb                	jne    40d9a0 <dense4::fixed_block(dense3::Streams, dense3::Entry const*, unsigned long const*, unsigned int)+0x140>
  40d9d5:	48 8b 5d 60          	mov    rbx,QWORD PTR [rbp+0x60]
  40d9d9:	b8 01 00 00 00       	mov    eax,0x1
  40d9de:	48 39 5d 50          	cmp    QWORD PTR [rbp+0x50],rbx
  40d9e2:	75 bc                	jne    40d9a0 <dense4::fixed_block(dense3::Streams, dense3::Entry const*, unsigned long const*, unsigned int)+0x140>
  40d9e4:	eb bc                	jmp    40d9a2 <dense4::fixed_block(dense3::Streams, dense3::Entry const*, unsigned long const*, unsigned int)+0x142>
  40d9e6:	e8 45 df 1a 00       	call   5bb930 <__stack_chk_fail>

Disassembly of section __libc_freeres_fn:

Disassembly of section .fini:
